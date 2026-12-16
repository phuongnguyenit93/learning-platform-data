# Choosing Decision Tables for Multi-Condition Rules

In **VALIDATION_TESTING_TEST_DESIGN**, many defects appear when a business outcome depends on multiple conditions simultaneously. An operation may be accepted when the user has permission, the account is active, and the data is valid; if even a single condition fails, the system may reject it or choose a different handling path. If tests are written for each condition in isolation, the team can easily miss important combinations or fail to notice that two conditions interact.

A decision table represents combinations of conditions and their corresponding actions. This technique is especially suitable when testing a rule with multiple branches, where each branch is determined by an explicit combination of conditions. However, not every multi-input problem requires a decision table. It is necessary to choose the right scope, granularity, and table form so that the table reflects the actual rule while remaining convertible into useful test cases.

## 1. What problem does a decision table solve?

A decision table is a way of describing business logic using condition rows and action rows, together with rule columns. Each rule column represents a combination of conditions and the actions that must occur when that combination is satisfied.

A table typically has four parts:

- **Condition stub:** the list of conditions affecting the decision.
- **Condition entries:** the value of each condition in each rule, such as Yes/No or a value from a choice set.
- **Action stub:** the possible actions or outcomes.
- **Action entries:** which actions must be executed under each rule.

Simple example:

| Condition / Action | R1 | R2 | R3 |
|---|---|---|---|
| Is the user authenticated? | Yes | Yes | No |
| Does the user have permission? | Yes | No | – |
| Allow access | Yes | No | No |
| Return permission error | No | Yes | No |
| Return authentication error | No | No | Yes |

In this example, each column describes one rule. The table makes it possible to see both the conditions to be satisfied and the corresponding outcomes. When there are more conditions, the table reveals combinations that a disconnected list of tests might miss.

### Distinguishing conditions and actions

A condition is a fact evaluated before or during decision-making. An action is the result the system must perform after identifying the matching rule.

| Condition | Action |
|---|---|
| Account is active | Allow processing to continue |
| Available balance is sufficient | Record the transaction |
| Promotional code is still valid | Apply the discount |
| User does not have permission | Deny access and return result per contract |

Do not put an action such as "send confirmation email" into the condition section. Nor should an input state such as "order is awaiting payment" be recorded as an action. If a value is both used to make a decision and updated afterward, clearly distinguish the pre-action value from the update action.

## 2. When should a decision table be chosen?

Choose a decision table when a business decision depends on multiple conditions and the team needs to verify combinations among them.

Suitable indicators:

- Requirements contain many phrases like "if", "and", "or", "unless", "only when".
- An outcome changes according to combinations of multiple conditions.
- There are multiple different actions or outcomes depending on the rule.
- Conditions can be represented as discrete values or defined groups.
- The team needs to demonstrate that valid, invalid, and exception combinations have been considered.
- Defects may arise from omitted conditions, incorrect combinations, or wrong precedence order.

Suitable examples:

- Approving a transaction based on account status, balance, and limit.
- Applying a promotion based on membership tier, product type, and promotional code.
- Granting access based on role, permission, and resource ownership.
- Determining shipping fee based on zone, cart value, and item type.
- Selecting application processing based on completeness, verification status, and request type.

### Selection check questions

Before building a table, answer:

1. Is there a specific decision or group of actions to describe?
2. Can the conditions that directly affect the decision be listed?
3. Can the value of each condition be determined before selecting a rule?
4. Do combinations of conditions change the observable action or outcome?
5. Can valid, impossible, and prioritized combinations be identified?

If the answers are mostly yes, a decision table is usually a good choice. If the problem involves only a single field with clear value ranges, equivalence partitioning and boundary value analysis may be simpler. If the outcome depends on a sequence of states over time, a state transition model is usually more appropriate. Many problems require combining techniques rather than forcing everything into one table.

## 3. When should a decision table not be used as the primary technique?

A decision table is not the optimal choice for every type of input or behavior.

| Problem characteristic | Better-suited technique or needed combination | Reason |
|---|---|---|
| A single field has a continuous numeric domain and defects cluster around limits | Equivalence partitioning and boundary values | Combination tables do not describe values near thresholds well |
| Behavior depends on event order and prior state | State transition testing | Paths and state transitions need to be tested |
| Inputs have many configuration variables, primarily concerned with pairwise interactions | Pairwise / combinatorial testing | A full table can cause combinatorial explosion |
| Behavior is a multi-step sequential processing flow | Flow / end-to-end testing | Sequence and integration points need to be tested |
| Output is a complex arithmetic formula | Formula testing, reference oracle, and boundary values | A table only represents conditions, not the calculation itself |
| Requirements are still ambiguous or rules conflict | Clarify the specification first | Reliable expected results cannot be created from assumptions |

For example, if the system applies a fee by distance in km with multiple thresholds, use partitioning and boundary values to test the distance milestones. If the fee also depends on customer type and zone, a decision table can be used to express how condition groups combine, and then boundary checks can be applied to each fee threshold.

## 4. Choosing table scope and granularity

A useful decision table must describe a decision with clear boundaries. An overly broad table will contain many irrelevant conditions, making it hard to read and hard to trace. An overly small table may miss interactions between conditions.

### Choosing a single decision point

Identify:

- **Subject:** which order, account, transaction, or record does the decision apply to?
- **Timing:** at which step of the process does the decision occur?
- **Actor:** who or which system initiates it?
- **Outcome:** which action or state must the system choose?
- **Requirement scope:** which rules produce that decision?

For example, "whether to allow withdrawal?" is a clear decision point. Do not put login, account opening, identity verification, interbank transfer, and notification sending all into the same table if they belong to separate decisions.

### Choosing conditions with impact

Include in the table only conditions that can change an in-scope action or outcome. If a condition is always true in the test context or does not affect the decision under consideration, it can be recorded as a precondition instead of adding a condition row.

For example, when testing the decision of whether to allow withdrawal, the sandbox environment can be fixed in the precondition. There is no need to turn sandbox status into a table dimension if it is not the business rule being tested.

### Choosing sufficient granularity

Do not merge conditions with different meanings just to reduce the number of rows. For example, "valid account" may need to be split into "active" and "identity verified" if the two conditions can vary independently or lead to different outcomes.

Conversely, do not split a condition into multiple technical details if those details do not change the decision. Granularity should follow business rules and observable behavior.

## 5. Choosing table form by condition type

There are two common forms:

### Limited-entry decision table

Used when each condition has a small number of choices, usually Yes/No or True/False.

Example:

| Condition / Action | R1 | R2 | R3 |
|---|---|---|---|
| Is account active? | Yes | No | Yes |
| Is identity verified? | Yes | – | No |
| Allow creating transaction? | Yes | No | No |

This form is easy to read when conditions are boolean. However, avoid using Yes/No to hide multiple distinct states. For example, an account may be ACTIVE, SUSPENDED, CLOSED, or PENDING; if those states lead to different actions, keep the separate values.

### Extended-entry decision table

Used when a condition has multiple discrete values, value ranges, or data types.

Example:

| Condition / Action | R1 | R2 | R3 |
|---|---|---|---|
| Membership tier | GOLD | SILVER | BASIC |
| Discount rate | 10% | 5% | 0% |

For continuous values, define clear intervals before building the table. Whether boundaries are inclusive or exclusive must be recorded precisely. Then use boundary value testing to check right at the boundary and on both sides of it.

### Do not mix values with different meanings

A condition cell should use a consistent representation. If the condition is "sufficient balance", define sufficient relative to the transaction amount and fee-holding rules. If the condition is "membership tier", use the confirmed tier values. Do not use "Yes" in one column and "GOLD" in another without explaining the meaning.

## 6. Process for building a decision table

Follow this sequence:

1. **Lock the source rules.** Identify the requirements, version, and decision owner.
2. **Select the decision point.** Clearly state the question the system must answer.
3. **List conditions.** Separate the clauses that affect the decision.
4. **Define value domains.** Choose Yes/No, state sets, or specified intervals.
5. **List actions.** Record every meaningful outcome, including responses, states, and side effects.
6. **Create the rules.** Each column is a combination of conditions and its corresponding set of actions.
7. **Mark impossible combinations.** Clearly note the reason for exclusion instead of silently dropping columns.
8. **Check completeness and consistency.** Look for missing, duplicate, conflicting, or overlapping rules.
9. **Reduce with justification.** Merge columns only when the actions and testing intent are truly equivalent.
10. **Generate test cases and trace.** Each rule needs a suitable test or a reason why it is not tested separately.

## 7. Complete example: service trial eligibility decision

Suppose an illustrative requirement specifies:

- The user must have an active account.
- Identity must be verified.
- Payment method must be valid.
- Only when all three conditions are met does the system allow starting a trial.
- If any condition is not met, the system does not create a trial.

This is a decision with three boolean conditions. With three independent conditions, the full table has \(2^3 = 8\) combinations.

### Full table

| Condition / Action | R1 | R2 | R3 | R4 | R5 | R6 | R7 | R8 |
|---|---|---|---|---|---|---|---|---|
| Account active? | Yes | Yes | Yes | Yes | No | No | No | No |
| Identity verified? | Yes | Yes | No | No | Yes | Yes | No | No |
| Payment valid? | Yes | No | Yes | No | Yes | No | Yes | No |
| Allow starting trial | Yes | No | No | No | No | No | No | No |
| Create trial | Yes | No | No | No | No | No | No | No |

The table shows that only R1 is allowed to start the trial. However, if all rejection cases have the same behavior and there is no need to distinguish causes, the table can be reduced.

### Reduced table

The **–** symbol means the condition does not affect the action in that rule.

| Condition / Action | R1 | R2 | R3 | R4 |
|---|---|---|---|---|
| Account active? | No | Yes | Yes | Yes |
| Identity verified? | – | No | Yes | Yes |
| Payment valid? | – | – | No | Yes |
| Allow starting trial | No | No | No | Yes |
| Create trial | No | No | No | Yes |

The reduced table uses four rules instead of eight. R1 covers all cases where the account is inactive, regardless of the other two conditions. R2 applies only when the account is active but identity is unverified. R3 applies only when the first two conditions are met but the payment method is invalid. R4 is the case where all conditions are met.

**Condition for reduction:** Merged cases must have the same actions and not require distinguishing details within the test scope. If the system returns different error codes for an inactive account and an unverified identity, or must display different messages, keep the corresponding rules separate.

### Test cases derived from the table

| Test ID | Rule | Initial state | Expected result |
|---|---|---|---|
| TC-TRIAL-001 | R4 | Active account, verified identity, valid payment | Allow starting and create exactly one trial |
| TC-TRIAL-002 | R1 | Inactive account | Do not allow starting, do not create trial |
| TC-TRIAL-003 | R2 | Active account, unverified identity | Do not allow starting, do not create trial |
| TC-TRIAL-004 | R3 | Active account, verified identity, invalid payment | Do not allow starting, do not create trial |

Each test must verify the setup conditions before the action. For rejection rules, verify both that the state does not change and that no trial-creation side effect occurs.

## 8. When to use the "don't care" symbol and when not to

The **–** (don't care) symbol means the condition's value does not affect the actions in that rule. It is a powerful reduction tool, but misusing it can hide a business branch.

Use don't care only when:

- The condition has been evaluated not to change the rule's outcome.
- All remaining values of the condition lead to the same actions.
- There are no messages, error codes, states, or side effects that need to be distinguished.
- The source rule permits ignoring that condition in the context under consideration.

Do not use don't care merely because the team does not yet know the condition's value. If it is unknown or unspecified, explicitly record the gap and clarify it.

For example, if an inactive account causes the system to reject every trial request without checking identity or payment, the latter two conditions can be don't care for the action "whether to create a trial". However, if the system must record a specific rejection reason, they may still need to be evaluated and tested separately.

## 9. Checking completeness, consistency, and non-overlap

A decision table must be reviewed before converting it into test cases.

### Completeness

Every possible combination within the scope under consideration must be covered by a rule or explicitly marked as out of scope/impossible.

Review questions:

- Are there any condition combinations that have not appeared yet?
- Have any state values been overlooked?
- Is there a default case when no rule matches?
- Have empty, undefined, or missing data values been considered?

### Consistency

A combination must not simultaneously lead to conflicting actions if the requirements do not specify how to handle it.

For example, the same combination cannot both "allow access" and "deny access". If there are multiple independent actions, clearly record which actions can occur concurrently and which are mutually exclusive.

### Non-overlap

For tables using interval conditions or rules with wildcards, two columns may match the same input. If they produce different results, determine:

- Are the conditions truly mutually exclusive?
- Is there a precedence order between rules?
- Does a specific rule override a general rule?
- If multiple rules match, does the system select one or execute multiple actions?

Do not infer precedence order from column order in the table if the requirements do not specify it.

### Feasibility of rules

A column may describe an impossible combination. For example, "closed" and "pending verification" states may be mutually exclusive according to the account model. Note the reason why the combination is infeasible so readers understand why it is not tested.

## 10. Reducing a table without losing behavior

With \(n\) independent boolean conditions, the full table has \(2^n\) combinations. As n increases, the number of columns grows rapidly. Complexity can be reduced by:

- **Merging equivalent columns:** two or more columns with the same actions and differences only in conditions that do not affect the target.
- **Using don't care:** omitting a condition proven not to affect the outcome in the rule.
- **Eliminating impossible combinations:** documenting the reason based on domain constraints or the state model.
- **Splitting tables by decision:** separating independent decisions into separate tables, then testing the integration flow between them.
- **Using structured multi-value conditions:** grouping values by business rules instead of listing every raw value.
- **Prioritizing by risk:** retaining combinations with high impact, defect history, or complex interactions.

Do not reduce just to make the table shorter. If merging loses differences in responses, error codes, states, data, or side effects, the table has lost information that needs to be tested.

## 11. Decision tables and other techniques

Decision tables typically work well when combined with other test design techniques.

| Technique | Role | How to combine |
|---|---|---|
| Equivalence partitioning | Divide values of each condition into groups | Use partitions as values of condition entries |
| Boundary values | Check where the outcome changes at a threshold | Pick values just below, at, and just above the threshold in each rule |
| State transition | Describe states and events | Use a decision table for guards during state transitions |
| Pairwise | Reduce combinations of many factors | Use when pairwise interactions need testing and risk permits |
| Risk-based testing | Select rules needing deep testing | Prioritize combinations with high impact and likelihood |
| Cause-effect graph | Represent complex logical relationships | Convert cause-effect relationships into testable rules |

For example, a shipping-fee decision table has cart-value conditions from 0 to 500,000 and over 500,000. Equivalence partitioning defines the intervals; boundary values pick 499,999, 500,000, and 500,001; the decision table combines them with the delivery zone to determine the final fee.

Pairwise does not replace a decision table when requirements specify that a specific combination has a mandatory action. If a defect occurs only when three conditions are simultaneously true, pairwise may miss it. Use a full table or add critical rules when risk requires it.

## 12. From rules to test cases and evidence

Each rule needs to be converted into one or more test cases containing:

- **Rule ID:** the rule code in the table.
- **Requirement ID:** the source requirement or business rule ID.
- **Preconditions:** relevant actor, permissions, environment, and state.
- **Condition values:** the condition values of the rule column.
- **Input/action:** the data and action triggering the decision.
- **Expected result:** response, state, data, and side effects.
- **Evidence:** observation points and evidence to collect.

Example:

~~~text
Test ID: TC-TRIAL-003
Rule ID: R2
Requirement: REQ-TRIAL-01

Preconditions:
  - Account U-TEST-03 is active.
  - The account's identity is not verified.
  - Payment method is valid.
  - No trial has been created for the account yet.

Action:
  - Submit request to start trial.

Expected result:
  - System rejects per identity verification rule.
  - No trial is created.
  - Account state is unchanged.

Evidence:
  - Response per contract.
  - Trial lookup result.
  - Account state via supported business channel.
~~~

Do not record only PASS/FAIL. Record the actual result, setup data, rule checked, and evidence so it can be traced back when requirements change.

### Rule coverage

Rule coverage measures the proportion of rules to be tested that have at least one executed test. The formula can be used:

\[
\text{Rule coverage} =
\frac{\text{Number of executed rules}}
{\text{Total number of rules to test}} \times 100\%
\]

The denominator must be clearly defined: full table, reduced table, or the set of rules assessed as feasible and in scope. Do not count rules that were excluded without recording a reason.

Rule coverage alone does not prove the quality of expected results, correctness of data, or ability to detect all defects. It must be viewed alongside criteria such as condition coverage, actions, boundary values, risk, and actual evidence.

## 13. Common mistakes when selecting and building decision tables

1. **Using a table for a problem without a clear decision.** The table becomes an input list without defined actions or outcomes.
2. **Omitting auxiliary conditions.** A rule may depend on permissions, state, or background data, yet the table only considers primary inputs.
3. **Choosing overly granular conditions.** Too many rows make the table hard to understand and unnecessarily increase combinations.
4. **Merging different actions.** Both may reject, yet different error codes, states, and side effects may require separate rules.
5. **Using don't care arbitrarily.** An omitted condition may still affect the rejection reason or another action.
6. **Failing to distinguish impossible combinations from unexamined combinations.** Both disappear from the table, yet they have different meanings.
7. **Ignoring precedence order.** Overlapping rules can lead to indeterminate outcomes.
8. **Reducing before verifying.** Merging columns too early can hide a business branch.
9. **Not checking boundary values of interval conditions.** The table may be combination-correct yet wrong at the boundary.
10. **Not tracing to tests.** A table is created, but no test cases are generated or it is unknown which rules have not been executed.

## 14. Checklist for choosing decision tables

- [ ] There is a specific decision or group of actions that needs testing.
- [ ] Conditions that directly affect the decision have been identified.
- [ ] Value domains of each condition are taken from requirements or rules.
- [ ] An appropriate limited-entry or extended-entry table has been selected.
- [ ] Each column represents an explainable rule.
- [ ] Impossible combinations have documented reasons.
- [ ] No combinations within the scope to be tested are omitted.
- [ ] Overlapping rules, precedence order, and conflicting actions have been resolved.
- [ ] Don't care is used only when the condition truly does not affect the outcome.
- [ ] Reduction does not lose differences in responses, states, or side effects.
- [ ] Boundary values are tested for interval conditions.
- [ ] Each rule has a test case, expected result, and traceable evidence.
- [ ] Coverage level and remaining limitations are documented.

## 15. Practice exercise

A system decides whether to allow a refund according to an illustrative rule:

- The order must be in paid status.
- The refund request must be within the allowed time limit.
- The product must not belong to a category excluded from the refund policy.
- The requested amount must not exceed the remaining refundable amount.

Perform the following:

1. Identify the decision point and write the four conditions as testable propositions.
2. Choose limited-entry or extended-entry form for each condition and explain why.
3. Build a full table or a reduced table; explicitly record impossible combinations if any.
4. Determine actions and side effects for acceptance and rejection cases.
5. Check whether rules overlap or require precedence order.
6. Choose boundary values for the time limit and the remaining refundable amount.
7. Generate test cases for each important rule, tagged with Rule ID and Requirement ID.
8. Assess which rules require full testing due to financial impact or defect history.

**Self-assessment criteria:** The table completely describes the decision according to requirements; each rule has non-conflicting outcomes; excluded combinations have reasons; reduction does not hide behavior; test cases include inputs, initial state, expected result, and evidence.

Choosing an appropriate decision table turns multi-condition rules into a clear, reviewable, and traceable set of cases. When the decision scope is properly defined, conditions and actions are distinguished, combinations are thoroughly checked, and reductions are justified, the team can create test cases focused on the business branches that truly matter.