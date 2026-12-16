# Distinguishing Don't Care Conditions from Infeasible Combinations

Decision Table Testing describes how a system responds when multiple conditions combine. When a table has many conditions, the number of combinations grows rapidly. To keep tables readable and prevent test suites from bloating, designers often simplify conditions that do not affect a rule's outcome. However, not every combination that can be omitted from the table is omitted for the same reason.

Two concepts must be clearly distinguished:

- **Don't care condition:** in a specific rule, the condition can take any of the considered values while the observed action or outcome remains unchanged.
- **Infeasible combination:** a combination of values violates constraints of the data domain, business rules, or state model, so it cannot be a valid situation in the operational domain being modeled.

Both concepts can reduce the number of rules to represent, yet their meanings and testing approaches differ. A "don't care" mark does not mean data is contradictory; an infeasible combination is not a value that can be arbitrarily ignored. That combination may require a negative test to verify the system rejects invalid input.

## 1. Reviewing decision table structure

A decision table describes relationships between conditions and actions. Each column usually represents a *rule*, condition rows show input values, and action rows indicate what the system must do.

For example, a discount code policy has three conditions:

- Is the discount code still valid?
- Is the customer eligible to use the code?
- Does the merchandise subtotal meet the minimum threshold?

Actions can be accepting or rejecting the code. With three binary conditions, the full table has at most \(2^3 = 8\) combinations.

| Condition / Action | R1 | R2 | R3 | R4 | R5 | R6 | R7 | R8 |
|---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| Code still valid? | Yes | Yes | Yes | Yes | No | No | No | No |
| Customer eligible? | Yes | Yes | No | No | Yes | Yes | No | No |
| Order meets threshold? | Yes | No | Yes | No | Yes | No | Yes | No |
| Accept code | Yes | No | No | No | No | No | No | No |
| Reject code | No | Yes | Yes | Yes | Yes | Yes | Yes | Yes |

The full table shows every binary combination before applying constraints or reduction. It serves as the starting point to identify which rules share the same actions, which conditions genuinely have no impact, and which combinations cannot occur.

## 2. What is a don't care condition?

A condition is don't care for a rule when its value does not change the outcome the table is describing. If the condition can be Yes or No while the action remains identical, it can be represented with a dash `—` or `-` according to team convention.

For example, suppose policy states that an expired or inactive discount code is always rejected. When the goal is only to test the accept/reject decision, whether the customer is eligible or the order meets the threshold does not change that decision.

| Condition / Action | R1 |
|---|:---:|
| Code still valid? | No |
| Customer eligible? | — |
| Order meets threshold? | — |
| Accept code | No |
| Reject code | Yes |

The two `—` marks state that both values of each condition lead to the same action in this rule. They do not state that the system does not receive or check those fields in all situations.

### A don't care condition is always tied to the outcome under consideration

A condition may not affect one action while still affecting another action.

For example, when a discount code is expired:

- Accept or reject decision: customer eligibility and order value can be don't care if expired codes are always rejected.
- Displayed rejection reason: if the system always reports "Code has expired", those two conditions also do not affect the message.
- Analytics reporting: if the system must also record reasons like "customer ineligible" or "order below threshold", the conditions may still affect report data.
- Audit log: if the log must record all violated causes, those conditions are no longer don't care for audit outputs.

Therefore, before marking `—`, clearly define which outputs the table models: business decision, error code, message, side effects, logs, or all observable outcomes.

## 3. Verifying whether a condition is truly don't care

Do not mark a condition as non-impacting merely to reduce the number of columns. Verify by varying that condition alone while holding the remaining conditions in the rule constant.

For a rule with conditions `A`, `B`, `C`, to determine whether `C` is don't care when `A = No`, compare the two cases:

| A | B | C | Action |
|---|---|---|---|
| No | Yes | Yes | Reject |
| No | Yes | No | Reject |

If every in-scope output is identical, `C` can be reduced to `—` in the context `A = No`. Continue checking when `B = No` to ensure the reduction holds across the entire rule region.

A practical verification procedure:

1. Select a rule or group of combinations with the same base condition.
2. Keep the remaining conditions unchanged.
3. Flip the condition under inspection from Yes to No and vice versa.
4. Compare all relevant actions and observable outcomes.
5. Use `—` only if there is no difference within the defined output scope.
6. Document the assumption or source rule proving non-impact.

If either value changes an error code, message, state, or side effect that requirements care about, that condition is not don't care for the table being built.

### Don't care does not mean "unknown"

The following symbols carry different meanings:

| Representation | Meaning | Handling |
|---|---|---|
| `Yes` | Condition is true | Apply the corresponding branch |
| `No` | Condition is false | Apply the corresponding branch |
| `—` | Both Yes and No leave the rule's outcome unchanged | Can reduce the rule |
| `?` / Unknown | Value is unknown or not yet determined | Model unknown-data behavior if the system can receive it |
| Null / missing | No value or property omitted | Handle per data contract; do not assume don't care |
| N/A | Not applicable by context | State reason for non-applicability; differs from an arbitrary condition |

Never use `—` to hide unread requirements, missing data, or uncertainty about how the system handles a case.

## 4. What is an infeasible combination?

An infeasible combination is a value combination that cannot appear in the valid state space of the model under consideration because it violates a known constraint.

Constraint sources can include:

- **Data domain constraints:** a field accepts only one of the defined values.
- **Mutual exclusion constraints:** two options cannot be simultaneously true.
- **Dependency constraints:** the value of one field depends on another field.
- **Temporal constraints:** end time must be after start time.
- **State constraints:** an event is valid only in certain states.
- **Arithmetic constraints:** component totals must equal the overall total or counts must not exceed capacity.
- **Workflow constraints:** a step cannot occur before a mandatory prerequisite step.

For example, a booking has `start_at` and `end_at` with the rule `start_at < end_at`. The combination `start_at >= end_at` cannot be a valid booking. When building a decision table for behaviors of a valid booking, these combinations lie outside the valid domain.

### Infeasible combinations require justification

Never call a combination infeasible just because it is rare, hard to create test data for, or unseen in the test environment. Evidence is required from contracts, business rules, data models, state models, or technical constraints.

Examples:

- `contact_method` is a single-valued enum accepting only `EMAIL` or `SMS`: having both values simultaneously cannot be represented in that enum field.
- `child_count <= party_size`: `child_count = 4` with `party_size = 2` is not in the valid booking domain.
- A `CLOSED` order cannot transition directly to `PENDING` per the approved state model: this transition is not valid.

If the system can receive contradictory inputs via API, import, or integration, that combination can still appear at the system boundary. In that case, test how validation rejects or handles it; do not eliminate it entirely from the testing strategy.

## 5. Distinguishing don't care and infeasible combinations

The two concepts differ in their core question:

- Don't care: **does the condition's value change the rule's outcome?**
- Infeasible: **can this combination of values exist in the model's valid domain?**

| Criterion | Don't care condition | Infeasible combination |
|---|---|---|
| Nature | Condition does not affect a rule's output | Combination violates constraints or is unreachable |
| Condition values | Can be Yes or No | One or more values combine invalidly |
| Effect in table | Reduces multiple rules sharing the same action | Removes combination from valid rules, or moves it to invalid-input checks |
| Basis | Comparing outputs when changing the condition's value | Data, logical, temporal, or state constraints |
| Implication for tests | A representative can be chosen if output truly does not change | May need negative tests to verify rejection or safe handling |
| Risk if confused | Missing distinct outputs | Missing the system's ability to accept contradictory data |

A condition can be don't care in a valid rule, while a specific combination of multiple conditions is infeasible. The two concepts are not mutually exclusive; they answer different questions.

## 6. Don't care example: expired discount code

Suppose a simple policy only requires determining whether a code is applied or not. Confirmed rules:

1. The code must still be valid.
2. The customer must be eligible.
3. The order must reach at least 300,000 VND.
4. If the code is no longer valid, the system rejects the code.

When the output is only accept/reject, an invalid code means customer status and order value do not change the decision. Four combinations can be reduced into one rule:

| Condition / Action | R1 |
|---|:---:|
| Code still valid? | No |
| Customer eligible? | — |
| Order meets threshold? | — |
| Accept code | No |
| Reject code | Yes |

### What happens if rejection reasons must be displayed?

Suppose requirements add a message-priority rule: an expired code is always reported before any other reason. Then, even if the customer is ineligible and the order is below threshold, the message remains "Code has expired". The other two conditions remain don't care for both decision and message.

However, if requirements specify returning a list of all invalid reasons, customer eligibility and order value can affect the response content. In that case, `—` cannot be used for the error-list output.

This example shows that reduction depends on the exact actions included in the table. Clearly define the outcome scope before simplifying.

## 7. Infeasible combination example: constraint between guest count and child count

Suppose booking rules specify:

\[
1 \le party\_size \le 8
\]

\[
0 \le child\_count \le party\_size
\]

If `party_size = 2`, `child_count = 3` violates the cross-field constraint. This is not don't care: the system must not arbitrarily accept or ignore the child-count condition. This combination lies outside the valid booking domain.

| `party_size` | `child_count` | Feasibility | Handling to test |
|---:|---:|---|---|
| 2 | 0 | Feasible | Accept if other conditions are valid |
| 2 | 1 | Feasible | Accept if other conditions are valid |
| 2 | 2 | Feasible | Accept at the relationship boundary |
| 2 | 3 | Infeasible | Reject because child count exceeds total guests |
| 0 | 0 | Infeasible | Reject because `party_size` is below limit |
| 9 | 1 | Infeasible | Reject because `party_size` exceeds limit |

### Do not eliminate negative tests

When building a table for valid bookings, the combination `party_size = 2`, `child_count = 3` can be omitted from the valid business rules. However, a separate validation test is still needed to verify:

- The request is rejected with the appropriate error code or message.
- No valid booking is created.
- No space is reserved or capacity deducted.
- No confirmation notification is sent.
- Logs or audits record the event per requirements.

Omitting this combination without testing it at the validation layer may allow the system to accept contradictory data and produce an invalid state.

## 8. Distinguishing infeasible combinations from disallowed combinations

In practice, three additional concepts should be distinguished:

1. **Unrepresentable:** the data structure or enum type does not allow creating that combination. For example, a single-valued enum cannot hold two values simultaneously.
2. **Impossible in the valid model:** the combination violates a business or state invariant. For example, child count greater than total guest count.
3. **Sendable but disallowed:** the input can still reach the API, yet the system must reject it. For example, a client sends child count greater than total guests in the payload.

The first two types can be considered infeasible in the valid domain. The third type is an intentional negative testing scenario. Do not apply the same label and ignore all three.

Example with contact preferences:

| Modeling approach | Simultaneous `EMAIL` and `SMS` combination | Handling |
|---|---|---|
| One enum field `contact_method` | Cannot represent two values at the same time | Test valid enum values and out-of-set values |
| Two booleans `use_email`, `use_sms`, requiring exactly one true | Both can be sent as true | Negative test verifying validation rejects the combination |
| Both channels allowed, one is primary | Combination with both true is valid | Test primary-channel selection rules |

Do not conclude that `EMAIL = Yes`, `SMS = Yes` is infeasible if the product model allows both channels. Read the contract and data structures accurately.

## 9. Detecting infeasible combinations via constraints

To identify infeasible combinations, list constraints before generating the entire table.

### Domain and data type constraints

For example, `account_status` accepts only `ACTIVE`, `SUSPENDED`, or `CLOSED`. `ACTIVE` and `CLOSED` simultaneously cannot exist in a single-valued enum field. If the model uses multiple boolean flags, determine whether multiple flags may be enabled at once.

### Mutual exclusion constraints

For example, a shipping method can choose only one of `PICKUP`, `STANDARD`, or `EXPRESS`. If data is represented as booleans, combinations with multiple methods enabled simultaneously may be invalid under policy.

### Dependency constraints

For example, `child_count <= party_size`, `discount <= subtotal`, or `end_at > start_at`. Express them as explicit conditions to check combinations.

### State and event constraints

An event may be valid only in one state. For example, an order can be refunded only after successful payment. In a decision table, the combination "unpaid status" and "refund approved" is invalid according to the model.

However, events can arrive late or duplicated from an external service. When the system can receive such an event, test safe handling: reject, idempotent ignore, or route to an investigation queue per contract.

### Temporal constraints

For example, start time must precede end time; delivery date must fall within the contract period; expiration time must follow issue time. Combinations violating temporal ordering do not belong to the valid domain, yet they can be sent to an API and require rejection tests.

## 10. Reducing decision tables with don't care

After building the full table and determining actions, rules that differ only in non-impacting conditions can be combined.

For example, the eight-combination discount code table can be reduced to:

| Condition / Action | R1 | R2 | R3 | R4 |
|---|:---:|:---:|:---:|:---:|
| Code still valid? | No | Yes | Yes | Yes |
| Customer eligible? | — | No | Yes | Yes |
| Order meets threshold? | — | — | No | Yes |
| Accept code | No | No | No | Yes |
| Reject code | Yes | Yes | Yes | No |

Interpretation:

- R1: code is invalid, other conditions have no impact.
- R2: code is valid but customer is ineligible, order value has no impact.
- R3: code is valid, customer is eligible, but order is below threshold.
- R4: all three conditions are met, accept code.

These four rules cover the eight binary combinations of the simple model. However, this reduction is only valid if the evaluated output is accept/reject and messages or side effects do not create unmodeled differences.

### When not to merge rules

Do not merge two rules merely because they share the same final action if observable outcomes differ. For example, both an expired code and an ineligible customer result in rejection, yet if error codes differ, the rules still need to be distinguished.

| Situation | Action | Error code |
|---|---|---|
| Code expired | Reject | `COUPON_EXPIRED` |
| Customer ineligible | Reject | `CUSTOMER_NOT_ELIGIBLE` |

If the table verifies both actions and error codes, the two cases are not equivalent and cannot be merged into one generic rule without losing reason information.

## 11. Handling infeasible combinations during table construction

A sound workflow is:

1. List all conditions and value domains.
2. Generate initial combinations across each condition's domain.
3. Apply data, business, temporal, and state constraints.
4. Mark infeasible combinations and record the violated constraint.
5. Separate combinations that can be sent into the system as validation negative tests if needed.
6. For feasible combinations, determine actions and expected results.
7. Simplify rules with don't care only after verifying outputs remain unchanged.
8. Check that the table covers all feasible combinations and contains no conflicting rules.

A combination analysis table can include columns:

| Combination ID | Conditions | Feasible? | Rationale | Handling group |
|---|---|---|---|---|
| C-01 | `party_size=2`, `child_count=1` | Yes | Satisfies `child_count <= party_size` | Valid business table |
| C-02 | `party_size=2`, `child_count=3` | Not in valid domain | Violates `child_count <= party_size` | Validation negative test |
| C-03 | `party_size=0`, `child_count=0` | Not in valid domain | Violates `party_size >= 1` | Validation negative test |

It is not necessary to list every unrepresentable combination at the data layer. However, important constraints and how they affect the test domain must be clearly documented.

## 12. Checking table completeness and consistency

After reducing, verify the table with these questions:

- Is every feasible combination in scope covered by at least one rule?
- Do rules overlap in a way that produces two conflicting actions?
- Does `—` truly have no impact on every output under consideration?
- Do infeasible combinations have justification from confirmed constraints?
- Do invalid combinations that can be sent into the system have negative tests?
- Are distinct outcomes such as error codes, messages, and side effects kept separate when needed?
- Has any condition been omitted from the table yet still affects the decision?

### Overlapping rules

A rule using don't care can cover multiple combinations. If two rules both cover a combination yet require different actions, the table is inconsistent or missing a priority rule.

Example:

| Condition / Action | R1 | R2 |
|---|:---:|:---:|
| Code still valid? | No | — |
| Customer eligible? | — | Yes |
| Accept code | No | Yes |

R2 includes the case where the code is invalid and the customer is eligible, yet R1 requires rejection. The two rules overlap and conflict. R2 must be fixed to `Code still valid = Yes` or a clear precedence mechanism must be defined.

### Uncovered rules

If a feasible combination matches no rule, the table has a gap. Add a rule or establish that the combination is genuinely infeasible via an approved constraint.

Never mark a combination as infeasible just to patch a gap in the table.

## 13. Converting decision tables into test cases

Once rules are defined, each rule must be linked to appropriate test cases. If using don't care, a representative value can be chosen for each non-impacting condition in a run, though additional tests should be considered to confirm non-impact when risk is high.

Example R1: code invalid, customer and order value are don't care.

| Test ID | Code valid | Customer eligible | Order meets threshold | Expected |
|---|---|---|---|---|
| TC-DT-001 | No | Yes | Yes | Reject code |
| TC-DT-002 | No | No | No | Reject code |

TC-DT-001 and TC-DT-002 help test two different configurations of the don't care conditions. If goals and risk only require one representative, one test can be picked; if the goal is to prove conditions genuinely have no impact or to check logs/reasons, more tests are needed.

For infeasible combinations, test cases must check rejection responses and side effects. Example:

| Attribute | Value |
|---|---|
| Test case ID | TC-DT-NEG-003 |
| Objective | Reject booking where child count exceeds total guests |
| Preconditions | Room exists, customer has booking permission, other data valid |
| Input | `party_size = 2`, `child_count = 3` |
| Step | Submit booking creation request |
| Expected result | Validation rejects with child-count constraint error; no booking created; capacity unchanged |
| Evidence | Request/response, error code, query verifying no record and capacity state |

## 14. When should tables and tests be expanded?

An initial decision table may be expanded when requirements add new outputs or conditions.

Consider expanding when:

- Error codes or messages need to be distinguished across multiple causes.
- There are differing auxiliary actions such as audit logging, sending notifications, or holding resources.
- An added condition changes the decision.
- Priority rules among multiple errors change.
- New statuses or user types are introduced.
- A don't care assumption is refuted by new requirements or real defects.
- A combination previously deemed infeasible can now occur due to model changes.

When expanding, re-review already-reduced rules as well. A `—` mark may no longer hold if a new condition makes that value affect the outcome.

## 15. Common mistakes

- **Marking don't care just to reduce column count:** failing to verify whether actions and auxiliary outputs genuinely remain unchanged.
- **Confusing don't care with unknown:** using `—` in place of missing information or null data.
- **Merging rules just because both accept/reject:** dropping distinct error codes, messages, or side effects.
- **Calling rare combinations infeasible:** lacking justification from constraints.
- **Dropping negative tests:** removing invalid combinations from the valid table and then forgetting to test validation at the API.
- **Confusing unrepresentable with disallowed:** failing to distinguish structural limits from business rules.
- **Not checking overlapping rules:** two columns both apply yet require opposing actions.
- **Leaving gaps in the table:** a feasible combination matches no rule.
- **Not updating assumptions:** requirements change, yet `—` marks and the infeasible-combination list remain unchanged.

## 16. Checklist for reviewing don't care and infeasible combinations

| Criterion | Question |
|---|---|
| Output scope | Is the table testing decisions, messages, error codes, or also side effects? |
| Don't care | Does flipping the condition Yes/No keep all relevant outputs unchanged? |
| Justification | Is there a rule or evidence supporting the reduction? |
| Notation | Is `—` consistently defined and not interpreted as null/unknown? |
| Feasibility | Does an excluded combination violate a specific constraint? |
| System boundary | Can an invalid combination be sent via API/import/integration? |
| Negative tests | Do sendable-but-disallowed combinations have validation tests? |
| Coverage | Does every feasible combination match at least one rule? |
| Conflicts | Do overlapping rules produce conflicting actions? |
| Traceability | Are constraints, rules, test cases, and results linked? |
| Changes | Is don't care re-reviewed when new conditions or actions are added? |

## 17. Practical workflow

When building or reducing a decision table, follow this sequence:

1. Define the objective and all outputs to test.
2. List conditions, possible values, and each condition's domain.
3. Generate initial combinations within the model scope.
4. Apply constraints to separate feasible and infeasible combinations.
5. Document justification for each excluded combination; separate cases sendable into the system as validation negative tests if needed.
6. For feasible combinations, determine actions and expected results.
7. Vary each condition to verify whether it truly has no impact in each rule.
8. Use `—` to reduce only when all in-scope outputs stay unchanged.
9. Check that the table has no gaps, overlaps, or conflicting actions.
10. Create representative tests and negative tests, linking them to requirements, constraints, and risks.
11. Re-review whenever rules, data models, or system actions change.

Don't care helps reduce a rule when a condition does not alter the outcome; infeasible combinations are identified through constraints and lie outside the valid scenario domain. Properly distinguishing the two concepts keeps decision tables concise without hiding validation defects, messages, or side effects. Every dash needs justification of non-impact, while every excluded combination needs justification of infeasibility and appropriate test handling.