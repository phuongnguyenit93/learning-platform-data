# Decision Modeling from Conditions and Actions

When a feature must choose an outcome based on multiple business conditions, reading text descriptions alone is rarely enough to see all possible cases. A condition can be true or false, multiple conditions can combine with one another, and a single request can trigger one or more actions. If a combination is missed, the system may mishandle a rare branch even though common cases still work.

**Decision modeling** represents the relationship between conditions and actions through explicit rules. A decision table is a common representation: each column is a rule, the condition section describes the input combination, and the action section describes the outcomes to execute. From this table, the designer can detect missing or conflicting rules, create well-grounded test cases, and measure coverage per rule.

In test design, decision modeling helps turn requirements and business rules into test cases with clear inputs, expected results, and traceability links. This technique is particularly useful for approval flows, fee calculations, promotions, authorization, eligibility determination, and multi-branch request handling.

## Learning Objectives

After this lesson, learners can:

- Distinguish conditions, condition values, actions, and decision rules.
- Convert text-based requirements into decision tables with defined scope and outcomes.
- Enumerate and inspect condition combinations, including invalid or impossible cases.
- Identify duplicate rules, conflicts, missing actions, and conditions that do not affect the outcome.
- Simplify decision tables when rules can be proven equivalent.
- Derive test cases from rules, choose representative data, and evaluate coverage.
- Maintain traceability across requirements, rules, test cases, and execution evidence.

## 1. Components of a Decision Model

A decision model describes how a system selects actions when receiving a combination of conditions. Before building a table, align on four components:

| Component | Meaning | Example |
|---|---|---|
| Decision scope | The feature, event, or moment when a decision must be made | Evaluating a refund request after the learner submits a request |
| Condition | Attribute or question that affects the outcome | Was the request submitted within the refund deadline? |
| Condition value | Values each condition can take | Yes / No; or levels such as low, medium, high |
| Action | Outcome or effect the system must perform | Create a refund transaction; return a rejection reason |
| Rule | A combination of condition values with the corresponding action set | On time, completion within threshold, policy allows → approve refund |

A rule must have enough information to determine the actions. If the same combination of conditions can lead to two different outcomes and the documentation does not explain why, the model is not yet deterministic enough to serve as a test oracle.

### 1.1. Conditions must be expressible in testable terms

Conditions should be written as propositions whose value can be determined at decision time. For example:

- Request received within 168 hours from successful payment?
- Course completion rate does not exceed 20%?
- Course policy permits refunds?

Avoid overly broad conditions such as "valid learner?" if what "valid" means has not been defined. If one condition contains multiple independent factors, split them whenever each factor can alter the action. For example, "on time and has payment proof" should be split into two conditions if the system handles those two factors separately.

Conditions can be:

- **Binary:** true/false, yes/no.
- **Multi-valued:** one of several levels, types, or states, such as role being Guest, Member, or Administrator.
- **Range-based:** a number or datetime within an interval, such as an amount from 0 to the allowed limit.

For multi-valued conditions, explicitly list the value domain and determine whether values are mutually exclusive. Do not merge two values merely because they often lead to the same outcome without checking all related actions.

### 1.2. Actions must be observable

An action is the result the system must produce after evaluating conditions. An action can be:

- Accepting or rejecting a request.
- Creating, updating, or leaving data unchanged.
- Selecting a fee level, discount rate, or limit.
- Changing an object's state.
- Sending a notification, recording a reason, or routing a record for manual review.

Describe actions using observable or verifiable outcomes. "Process normally" is not a sufficiently clear action. "Create one refund request with an amount equal to the paid amount and status Pending" is a testable description if the contract specifies those attributes.

A single rule may trigger multiple actions simultaneously. In that case, the table should represent each action separately so the designer can verify both actions that must occur and actions that must not occur.

## 2. Converting Requirements into a Decision Table

Follow this process:

1. **Choose a decision with clear boundaries.** Identify the starting event, the object evaluated, and the moment the system must produce a result.
2. **Collect source rules.** Use confirmed requirements, acceptance criteria, specifications, contracts, and models; record the ID and version of each source.
3. **Extract conditions.** Convert descriptive sentences into propositions with determinable values; separate independent factors that can affect actions.
4. **Define value domains.** List binary or multi-valued options; clarify handling of missing, invalid, and boundary values.
5. **List actions.** Describe outcomes, side effects, states, and reasons to return.
6. **Create the rules.** Enumerate condition combinations within scope; assign actions to each combination strictly per sources.
7. **Review validity.** Look for impossible combinations, duplicate rules, conflicts, cases missing actions, and conditions that do not affect the outcome.
8. **Simplify with control.** Merge rules only when proven to have identical actions and differences solely in conditions that do not affect the decision.
9. **Derive test cases and traceability.** Pick data producing each rule to be covered; record expected results, source IDs, and evidence.

Do not start by mechanically filling in every combination. First understand the true business meaning of conditions and actions. A complete table built on wrong assumptions still produces wrong test cases.

## 3. Running Example: Course Refund Decision

Suppose an online learning platform has the following automated refund rules. This is an illustrative rule set for practicing modeling:

- **REFUND-01:** A request is considered on time if the system receives it no more than 168 hours after successful payment.
- **REFUND-02:** A learner meets the progress requirement if course completion does not exceed 20% at the time the request is submitted.
- **REFUND-03:** Only courses whose policy allows refunds are eligible for automated refunds.
- **REFUND-04:** If all three conditions above are met, the system creates a refund request in Pending status. If one or more conditions fail, the system does not create a refund transaction and returns all corresponding reasons.

The decision scope is a submitted refund request where the required data is available. Identity verification, fraud checks, or payment gateway errors are outside this example; if a product has those rules, add them to the corresponding model.

### 3.1. Identifying conditions and actions

| Code | Condition | Values |
|---|---|---|
| C1 | Request received within 168 hours from successful payment? | Y / N |
| C2 | Course completion rate does not exceed 20%? | Y / N |
| C3 | Course policy permits refunds? | Y / N |

The actions:

| Code | Action |
|---|---|
| A1 | Create a refund request in Pending status |
| A2 | Record reason "Request past deadline" |
| A3 | Record reason "Completion rate exceeds limit" |
| A4 | Record reason "Course not eligible for refund" |
| A5 | Do not create a refund request or payout transaction |

Rule REFUND-04 defines how actions combine: A1 occurs only when C1, C2, and C3 are all Y. If any condition is N, A5 must occur and each of actions A2, A3, A4 corresponding to the failing conditions must be recorded. Therefore, a single request can have multiple rejection reasons.

### 3.2. Enumerating the rules

Three binary conditions produce \(2^3 = 8\) combinations. The table below shows all combinations within the example's assumptions:

| Condition / Action | R1 | R2 | R3 | R4 | R5 | R6 | R7 | R8 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| C1: On time | Y | Y | Y | Y | N | N | N | N |
| C2: Progress met | Y | Y | N | N | Y | Y | N | N |
| C3: Policy allows | Y | N | Y | N | Y | N | Y | N |
| **A1: Create refund request** | Y | N | N | N | N | N | N | N |
| A2: Record past-deadline reason | N | N | N | N | Y | Y | Y | Y |
| A3: Record exceeded-progress reason | N | N | Y | Y | N | N | Y | Y |
| A4: Record ineligible-policy reason | N | Y | N | Y | N | Y | N | Y |
| **A5: Do not create refund request or transaction** | N | Y | Y | Y | Y | Y | Y | Y |

The symbol Y denotes yes/true or that the action must occur; N denotes no/false or that the action does not occur. In this table, all eight combinations can occur under the example's assumptions. If real-world data creates constraints making certain combinations impossible, document the reason clearly and do not create test cases simulating them as valid scenarios.

The key point is that actions are specified per rule rather than recording only a generic "pass" or "fail" result. As a result, test cases can verify accurately whether the system returns all reasons and whether it accidentally creates a transaction upon rejection.

## 4. Reading and Checking Table Correctness

After creating the table, review both its structure and business meaning. Common errors lie not in formatting, but in underdefined conditions or inconsistently assigned actions.

### 4.1. Completeness of combinations

With n independent binary conditions, there are at most \(2^n\) combinations. With conditions having varying numbers of values, the maximum number of combinations is the product of the value counts of each condition. For example, two binary conditions and one three-valued condition yield at most \(2 \times 2 \times 3 = 12\) combinations.

This is the mathematical number of combinations; it does not claim all are business-valid. Distinguish among:

- **Valid combinations:** can occur within the feature's scope.
- **Impossible combinations:** violate a confirmed constraint, such as a state that cannot simultaneously be Cancelled and Pending.
- **Unclear combinations:** documentation does not yet state whether they can occur; ask the requirement owner.

Do not mark a combination as impossible merely because test data is hard to create or because the current system does not support it yet. Exclusion reasons must come from confirmed rules or constraints.

### 4.2. Duplicate rules

Two columns with the same condition values and the same action set are duplicate rules. This may indicate:

- Duplicate entry in the table.
- Two sources describing the same case in different ways.
- A condition included that does not actually differentiate outcomes.

Check source IDs and the meaning of each column before deleting or merging. If two rules share the same inputs yet differ in actions, that is a conflict requiring resolution, not two cases to leave intact without explanation.

### 4.3. Conflicting rules or missing actions

A condition combination must not leave its outcome blank when the system is required to decide. If two mutually exclusive actions are both marked, determine whether they truly conflict. For instance, "record rejection reason" can co-occur with "do not create transaction", whereas "create refund transaction" cannot simultaneously be the outcome of a rejected rule in this example.

Helpful review questions include:

- Does every valid combination have actions assigned?
- Does any rule both accept and reject the same request?
- Which actions must always occur or must strictly never occur?
- If multiple conditions fail, does the system return one reason or all reasons?
- Do actions have an execution order or can they run concurrently?
- Are there side effects that must be prevented when a decision fails?

### 4.4. Conditions that do not affect the decision

A condition may not affect the actions in a specific rule. In that case, the table can use the "-" symbol (don't care) instead of listing Y and N separately. However, use "-" only when both values lead to the exact same actions within the rule under consideration.

For example, if policy states that all overdue requests are rejected regardless of course progress or policy type, a priority rule can be written as:

| Condition / Action | R-OVERDUE |
|---|---:|
| C1: On time | N |
| C2: Progress met | - |
| C3: Policy allows | - |
| A1: Create refund request | N |
| A2: Record past-deadline reason | Y |
| A5: Do not create refund request or transaction | Y |

This collapsed rule is valid only if the requirement actually mandates the outcome above for all values of C2 and C3. If the system must still record additional reasons regarding progress or policy, those two conditions cannot be ignored in the output actions. The "-" symbol does not mean data may be missing or need not be tested; it means only that the value of that condition does not change the actions of the rule in question.

## 5. Simplifying Decision Tables

As the number of conditions grows, a full table can become large and hard to read. Simplification groups rules with identical actions without losing test meaning.

Two rules can be merged if:

1. They differ only in one or more conditions that are replaced by "-".
2. Both rules have the exact same set of actions.
3. Merging does not lose output information, reasons, side effects, or traceability requirements.
4. All merged combinations are valid or governed by the same confirmed rule.

For example, if both R2 and R4 produced the exact same rejection outcome with the ineligible-refund reason, and C1 and C2 did not alter the actions in those two columns, merging them could be considered. However, in the full refund table above, R2 and R4 differ in action A3: R4 must also record the exceeded-progress reason. Therefore, those two columns cannot be merged if all reasons must be returned.

Table simplification is a verifiable transformation, not cosmetic cleanup. After every merge, expand the rules again to confirm that every original combination still receives the right actions.

## 6. From Decision Rules to Test Cases

Each test case needs to create a specific condition combination and verify all corresponding actions. A test case should record at least:

- Test case ID and rule ID.
- Preconditions, data state, and required permissions.
- Input data that produces the condition values.
- Execution steps to trigger the decision.
- Expected results, including actions that must occur and actions that must not occur.
- Links to the supporting requirement, specification, or contract.

### 6.1. Deriving test cases per rule

From the eight-rule table of the refund example, the following representative test suite can be created:

| Test case ID | Rule | Data and preconditions | Expected result |
|---|---|---|---|
| TC-REF-001 | R1 | Request after 24 hours; 10% completed; policy allows | Create one Pending refund request; record no rejection reasons |
| TC-REF-002 | R2 | Request after 24 hours; 10% completed; policy disallows | Do not create refund request or transaction; record refund-ineligible reason |
| TC-REF-003 | R3 | Request after 24 hours; 35% completed; policy allows | Do not create refund request or transaction; record progress-exceeded reason |
| TC-REF-004 | R4 | Request after 24 hours; 35% completed; policy disallows | Do not create refund request or transaction; record both progress and policy reasons |
| TC-REF-005 | R5 | Request after 200 hours; 10% completed; policy allows | Do not create refund request or transaction; record past-deadline reason |
| TC-REF-006 | R6 | Request after 200 hours; 10% completed; policy disallows | Do not create refund request or transaction; record past-deadline and refund-ineligible reasons |
| TC-REF-007 | R7 | Request after 200 hours; 35% completed; policy allows | Do not create refund request or transaction; record past-deadline and progress-exceeded reasons |
| TC-REF-008 | R8 | Request after 200 hours; 35% completed; policy disallows | Do not create refund request or transaction; record all three rejection reasons |

These are representative test cases for the eight combinations. In practice, data must be set up so each condition achieves the exact desired value. For instance, payment time and request receipt time must be controlled under the same time zone or defined time standard; completion rate must be determined at the exact moment of request submission.

### 6.2. Testing boundary values within conditions

A decision table shows condition combinations, but does not automatically cover every value inside each condition. When conditions rely on thresholds, combine with boundary value analysis.

For the rule "no more than 168 hours":

- 167 hours, 59 minutes, 59 seconds: on time.
- Exactly 168 hours: on time according to the phrasing "no more than".
- 168 hours, 1 second: past deadline.

For the rule "completion rate does not exceed 20%":

- 19.99%: passes.
- 20%: passes.
- 20.01%: fails.

These values verify that the system evaluates C1 and C2 accurately. Afterward, still verify the action of the corresponding rule. For example, at exactly 168 hours, if C2 and C3 also pass, the system must select R1 and create a refund request.

If completion rate is stored as an integer or rounded, base test value selection on the data specification. Do not assume the system compares exact decimals if data has already been rounded beforehand.

### 6.3. Testing actions and side effects

For each rule, test both what the system must do and what it must not do. In the example:

- When R1 occurs, exactly one refund request must be created and no rejection reasons recorded.
- When R2 through R8 occur, no refund request or payout transaction may be created.
- If multiple conditions fail, all corresponding reasons must be returned.
- Reasons must not be omitted or duplicated.
- Rejection must not alter account balance or payment status unless permitted by the contract.

Oracles may include API responses, refund request records, transaction statuses, lists of reason codes, and before/after processing data. Checking only a UI message is insufficient if rules also require guarantees on server-side data.

## 7. Coverage of a Decision Model

Coverage should be described with specific criteria. A test suite may trigger every action yet still miss important condition combinations.

| Criterion | Meaning | When useful |
|---|---|---|
| Action coverage | Each action is triggered at least once | Verifies main outcomes have been executed |
| Condition coverage | Each condition takes every meaningful value at least once | Detects conditions stuck at a single value |
| Rule coverage | Each rule in the table is executed at least once | Verifies every modeled combination |
| Condition combination coverage | Condition value combinations within scope are executed | Suitable when all combinations have business meaning |

With the refund table's eight valid rules, full rule coverage requires executing at least one test case for each rule. Action coverage alone is weaker: one test might trigger A1 and another A2, while combinations such as simultaneously past deadline and over progress remain untested.

As the number of conditions increases, combinations can grow exponentially. If testing all is infeasible, the team must pick combination-reduction criteria such as pairwise or risk-based prioritization, while explicitly documenting achieved coverage and excluded combinations. Pairwise ensures each pair of condition values appears in the selected tests; it is not equivalent to full rule coverage and does not prove all interactions of three or more conditions are correct.

For high-criticality logic, stricter criteria such as Modified Condition/Decision Coverage (MC/DC) may be needed. When applied, specify the criterion in the test plan and demonstrate that each condition can independently change the decision outcome as required by that criterion. Do not assume MC/DC is necessary for every decision table.

## 8. Decision Tables and Related Behavior Models

Decision tables focus on the relationship between condition combinations and actions. Several other models offer complementary views:

| Model | Focus | When to use |
|---|---|---|
| Decision table | Condition combinations and action sets | Multiple conditions jointly affect a single decision |
| Decision tree | Evaluation order and branches leading to outcomes | Sequential decision flow where order or paths need to be expressed |
| State transition model | Current state, events, and next state | An action's outcome alters an object's lifecycle |
| Cause-effect graph | Logical relationships between inputs and outputs | Many logical conditions need analysis before writing test cases |

A decision tree can represent the same logic as a decision table while emphasizing paths. If the system stops immediately upon encountering the first failing condition, branch order can affect messages or performance. If the system evaluates all conditions and returns multiple reasons, a decision table usually captures co-occurring actions more completely.

Do not use a decision table to replace a state model when actions depend on prior state or event history. In that case, current state can become a condition in the decision, or a separate state transition model is needed to avoid missing event ordering.

## 9. Issues to Clarify Before Finalizing the Model

A decision table is trustworthy only when conditions and actions are sufficiently defined. Record clarification questions when encountering these situations:

- **Ambiguous conditions:** "on time", "low completion", "eligible" without thresholds or evaluation timestamps.
- **Unclear boundary values:** unknown which group a value equal to the threshold belongs to.
- **Missing values:** unclear how null, empty, or omitted fields are handled.
- **Multiple failing conditions:** unclear whether the system returns the first reason or all reasons.
- **Action ordering:** unclear which action must happen first or which runs only after another succeeds.
- **Precedence rules:** two rules match simultaneously yet specify different actions.
- **Impossible combinations:** no confirmed source supports the constraint making that combination infeasible.
- **Side effects:** unclear which data must remain unchanged when a decision is rejected.
- **Time-varying conditions:** unclear whether to use data at request submission, processing time, or completion time.

For example, if a refund request is submitted on time but processed after the learner continued studying and exceeded 20% completion, the source must specify when completion rate is read. Without a rule, it is impossible to conclude which test case is correct from the table alone.

When two rules could match at once, establish whether the system applies a precedence rule, combines actions, or treats it as a specification defect. Do not infer precedence from column order in the table. Order matters only when documented explicitly.

## 10. Maintaining Traceability and Managing Change

Each condition and action should link to its originating source. Each rule should indicate which test cases verify it. This traceability helps assess impact when policies change.

Example traceability matrix:

| Source | Condition / Action | Rules | Test cases |
|---|---|---|---|
| REFUND-01 | C1: Request within 168 hours | R1–R4, R5–R8 | TC-REF-001 to TC-REF-008 |
| REFUND-02 | C2: Completion not exceeding 20% | R1, R2, R5, R6 and failing rules | TC-REF-001 to TC-REF-008 |
| REFUND-03 | C3: Policy allows | R1, R3, R5, R7 and failing rules | TC-REF-001 to TC-REF-008 |
| REFUND-04 | A1–A5: Create request, record reasons, and create no transaction on rejection | R1–R8 | TC-REF-001 to TC-REF-008 |

When the deadline threshold changes from 168 hours to 120 hours, update the definition of C1, boundary data, affected test cases, and all outcome documentation. When the policy changes from "return all reasons" to "return the highest-priority reason first", actions A2–A4 and test cases with multiple failing conditions must be revisited.

The matrix should store source IDs and versions, change approver, test case status, and links to run evidence. If a rule is retired, record the reason and retirement date to prevent old test cases from continuing to be counted as covering current requirements.

## 11. Review Checklist Before Finalizing the Model

- [ ] Decision scope, triggering event, and evaluation timing are clear.
- [ ] Every condition is a determinable proposition.
- [ ] Value domains for binary and multi-valued conditions are defined.
- [ ] Thresholds, units, timestamps, and boundary rules are confirmed.
- [ ] Every action describes an observable or verifiable outcome.
- [ ] Valid combinations have corresponding rules and actions.
- [ ] Impossible combinations are backed by confirmed sources.
- [ ] No unresolved duplicate or conflicting rules exist.
- [ ] Multi-failure rules specify reason reporting and side effects.
- [ ] The "-" symbol is used only when a condition genuinely does not affect actions.
- [ ] Test cases are linked to rules and sources; data accurately produces each combination.
- [ ] Coverage is measured by chosen criteria with limitations documented.

## Conclusion

Decision modeling turns condition-action rules into a testable structure. By clearly defining scope, conditions, value domains, actions, and each combination, designers can spot missing branches, conflicting rules, and unspecified outcomes. Once confirmed, a decision table becomes the basis for generating test cases, checking both required actions and prevented side effects, measuring coverage, and tracing impact when business rules change.
