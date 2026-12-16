# Finding Conflicts, Missing Rules, and Unclear Precedence Order

A decision table may appear complete yet still lead to indeterminate behavior. A combination of conditions may match no rule; two rules may both match while requiring different actions; or the table may list multiple actions without stating which action takes priority. These issues commonly arise when requirements are added across multiple discussions, when policies reside in separate documents, or when a table is reduced without re-verification.

Before using a decision table as the basis for generating test cases, check at least four properties: **completeness**, **consistency**, **determinism**, and **traceability**. A good table must state how every valid combination in scope is handled, provide clear reasons for impossible combinations, and specify how conflicts are resolved when multiple rules match simultaneously.

This lesson focuses on reviewing decision tables to find missing rules, duplicate or overlapping rules, conflicting actions, and unconfirmed precedence order. After finding an issue, the designer must turn it into a specific question for the business owner and create test cases to protect the confirmed decision.

## Learning objectives

After this lesson, learners will be able to:

- Check completeness and mutual exclusivity of rules in a decision table.
- Distinguish combinations lacking a rule from impossible combinations and don't care conditions.
- Detect duplicate, overlapping, conflicting rules and indeterminate actions.
- Identify implicit or differing precedence orders across sources.
- Evaluate policies for resolving multiple simultaneously matching rules.
- Formulate questions for the business owner to decide rather than guessing.
- Revise the model after rules are confirmed and recheck all combinations.
- Create test cases for gaps, conflicts, precedence, and prohibited actions.
- Maintain traceability from business sources to rules and test cases.

## 1. Four required properties of a decision table

A decision table describes conditions and actions for a defined decision scope. Before checking individual columns, confirm the table satisfies the following properties:

| Property | Check question | Signs of trouble |
|---|---|---|
| Completeness | Is every valid combination in scope handled? | There is a combination matching no rule |
| Mutual exclusivity (no unintended overlap) | Does a combination match multiple rules? | Multiple columns apply to a single input |
| Determinism | Does each combination have a clear outcome per policy? | Two rules give opposing actions or order is unclear |
| Traceability | Which source is each condition and action based on? | Unclear who confirmed the rule or where the rationale resides |

Not every table must make rules strictly mutually exclusive. Some systems intentionally allow multiple rules to match to combine actions, stack discounts, or apply a precedence policy. In those cases, the combination mechanism must be explicitly described. The problem is unintended overlap or lack of a confirmed resolution mechanism.

### 1.1. Defining scope before counting combinations

The number of combinations is meaningful only when the exact decision scope is known. Clearly record:

- The event or operation triggering the decision.
- The subject under evaluation and initial state.
- Conditions included in the table.
- Value domain of each condition.
- Conditions outside scope that are checked at another step.
- Actions or outcomes the table is responsible for determining.

For example, an enrollment table may assume the user is already authenticated and the course exists. If authentication is checked at another layer, there is no need to include a login condition in every rule of this table. However, that assumption must be recorded explicitly to avoid misunderstanding that the table covers authorization.

### 1.2. Calculating theoretical combinations

If a table has n independent binary conditions, the maximum theoretical number of combinations is:

\[
N = 2^n
\]

If conditions have different numbers of values, the maximum number of combinations is the product of each condition's value count. For example, three binary conditions and one three-value condition produce:

\[
N = 2 \times 2 \times 2 \times 3 = 24
\]

This is the mathematical number of combinations. Some combinations may be impossible due to business constraints; some may be excluded from scope; however, never exclude them merely because data is hard to create or has never occurred yet.

## 2. Distinguishing gaps, impossible combinations, and don't care conditions

These three cases are often confused yet have different meanings.

| Case | Meaning | Handling |
|---|---|---|
| Missing rule | A valid combination exists with no rule defining the outcome | Add a rule after the business owner confirms |
| Impossible combination | Combination violates a confirmed constraint | Document exclusion reason and ensure the system cannot produce that state in scope |
| Don't care | A condition's value does not alter the action of the rule under consideration | Use appropriate notation after proving both values yield the same result |

### 2.1. Missing rules

A combination is missed when no column in the table matches those condition values. For example, if a table describes only valid users and locked users, without saying how an account pending verification is handled, the pending-verification state may be a gap.

A gap does not mean the system will safely reject. The system might fall into a default branch, skip checks, or perform an unintended action. Expected results must be determined before creating official test cases.

### 2.2. Impossible combinations

For example, a record cannot simultaneously be in Cancelled and Pending Confirmation status if the state model defines the two states as mutually exclusive. This combination can be marked not applicable, but it must have justification from a confirmed model or invariant.

If a combination is merely "unlikely" or "not yet seen in data", that is not enough reason to exclude it. Distinguish business constraints from limitations of current test data.

### 2.3. Don't care conditions

A dash symbol usually represents a condition that does not affect the action in a rule. For example, if registration is closed, the rejection result does not depend on remaining seats:

| Condition | Registration closed rule |
|---|---|
| Is registration open? | N |
| Does learner meet prerequisites? | - |
| Are seats available? | - |
| Result | Reject because registration is closed |

This symbol does not mean a missing value, null data, or an unanalyzed combination. It is valid only when every possible value of that condition leads to the same set of actions in the rule under consideration. If the system must return additional reasons when another condition fails, that condition may no longer be don't care across the full output.

## 3. Identifying forms of conflict

Conflicts can appear in conditions, actions, scope, or specification sources. Common forms:

| Issue type | Manifestation | Example |
|---|---|---|
| Same input, different action | Two rules match the same combination, yet one accepts and the other rejects | One rule adds to waitlist, another rejects for missing prerequisites |
| Mutually exclusive actions | One column requires creating a transaction, another requires not creating it | Both confirming payment and marking transaction declined |
| Inconsistent condition | Same concept defined differently across rules | One document treats score 60 as passing, another requires greater than 60 |
| Inconsistent scope | Two sources use different timing or subjects | One rule checks at submission time, another checks at processing time |
| Missing or incomplete action | Primary outcome exists but mandatory side effect is omitted | Creating enrollment without updating capacity |
| Implicit ordering | Outcome depends on check order yet order is not described | First matching branch runs without a precedence specification |
| Source conflict | Requirements, API contract, and model produce different outcomes | API allows null field while business rule requires field mandatory |

Not every pair of different actions is a conflict. One rule may create a business record while another writes an audit log. Check whether actions can occur together and whether the contract allows combining them.

### 3.1. Checking actions per combination

For each combination, list all required actions. Then classify them:

- **Compatible:** can occur simultaneously and serve the business outcome together.
- **Complementary:** one action is a mandatory side effect of another action.
- **Mutually exclusive:** two actions cannot occur together per contract.
- **Unclear:** source does not state whether the two actions can be combined.

For example, "return error CAPACITY_REACHED" and "write rejection audit record" are compatible. "Create Confirmed enrollment" and "do not create enrollment" are mutually exclusive. "Send confirmation email" and "place on waitlist" must be determined by notification policy, not assumed.

## 4. Detecting duplicate and overlapping rules

Two rules can duplicate or overlap in several ways:

- **Exact duplicate:** identical conditions and identical actions.
- **Equivalent overlap:** match some common combinations and require the same action.
- **Conflicting overlap:** match at least one common combination yet require different actions.
- **Subsumption:** a general rule matches every combination of a specific rule.

Example:

| Condition | R1 | R2 |
|---|---:|---:|
| Registration open | Y | Y |
| Prerequisites met | Y | - |
| Seats available | N | N |
| Waitlist enabled | Y | Y |
| Action | Add to waitlist | Reject |

R2 subsumes R1's combination yet requires a different action. For an input matching R1, both rules apply simultaneously. This is a conflicting overlap if there is no confirmed precedence or action-combination mechanism.

### 4.1. Exact duplicate rules

If two columns share identical condition values and actions, it may be duplicate data entry or a rule split unnecessarily. Before merging, check:

- Do the two columns have different sources or purposes?
- Are there differences in auditing, notifications, or side effects?
- Is there a requirement for separate reporting under the two rules?
- Are versions or applicable scopes different?

If genuinely identical, they can be merged while retaining traceability links to all relevant sources. Do not delete a rule solely because two columns look alike.

### 4.2. General rules and specific rules

A rule using dashes can cover more combinations than a specific rule. Example:

- R1: registration open, learner does not meet prerequisites, regardless of seats → reject.
- R2: registration open, learner does not meet prerequisites, full capacity and waitlist enabled → add to waitlist.

R2 is a subcase of R1. If both are active, it is necessary to know which rule wins or which actions are combined. Do not assume the specific rule always has higher priority if sources have not confirmed it.

## 5. Precedence order when multiple rules match

When overlap exists, the system needs a clear resolution mechanism. Several common models:

| Mechanism | How it works | Needs confirmation |
|---|---|---|
| Explicit priority | Each rule has a priority level; higher-priority rule is chosen | Priority values, tie-breaking handling |
| Specificity wins | Rule with more specific conditions is chosen over general rule | How specificity is measured and handling when tied |
| First match | First rule in configured order is applied | Whether configuration order is stable and versioned |
| Combine actions | All compatible actions of matching rules are executed | Which actions may combine; handling conflicting actions |
| Deny overrides | If any deny rule matches, final outcome is deny | Whether to return all reasons or only priority reason |
| Permit overrides | An allow rule can override deny rules | Applicable scope and risk of bypassing controls |

These are different policy models, not default precedence orders. Choosing a mechanism is a business or architectural decision that must be recorded in the contract. For access-control systems, for instance, deny overrides may be suitable; for promotional programs, stacking some offers may be allowed while stacking others is prohibited.

### 5.1. Precedence by order must not be implicit

If the system uses first match, rule order is part of the specification. Swapping the positions of two rules can change the outcome even when conditions are unchanged. Therefore:

- Record order or priority level as an explicit field.
- Do not rely on display order in a document if the contract does not state that order takes effect.
- Test configuration and order changes after updates.
- Create tests for cases where multiple rules match simultaneously.

### 5.2. Precedence by specificity needs definition

Which rule is "more specific" is not always obvious. A rule with more conditions does not necessarily reflect higher business priority. For example, a rule by user group may be more specific than a rule by payment status, yet which group wins depends on policy.

If using specificity, define exact criteria, such as priority order by rule type, match degree, or hierarchical structure. Do not leave interpretation up to the implementer.

### 5.3. Combining multiple actions

If policy allows multiple rules to match and combine actions, check:

- Are the actions compatible and executable concurrently?
- Must any action run first?
- If one action fails, must another action roll back or compensate?
- Can duplicate notifications or transactions be created?
- Where is the final result recorded?

For example, a learner may receive a membership discount and a promo-code discount. If both promotions stack, calculation order, maximum cap, and rounding rules must be specified. If they do not stack, it must be defined which promotion is selected and why.

## 6. Decision table review workflow

Use the following workflow before turning a table into a test suite:

1. **Confirm scope and sources.** Record requirements, version, owner, actors, subject, and decision timing.
2. **Standardize conditions.** Each condition must have a clear definition, value domain, and evaluation timing.
3. **Standardize actions.** Distinguish primary outcome, mandatory side effects, and prohibited actions.
4. **Compute theoretical combinations.** Determine maximum combinations in scope.
5. **List valid combinations.** Use confirmed constraints to exclude impossible combinations; record rationale for each exclusion.
6. **Check gaps.** Find valid combinations matching no rule.
7. **Check overlaps.** Find combinations matching multiple rules and compare action sets.
8. **Check duplicates and subsumption.** Find identical rules or general rules covering specific rules.
9. **Check precedence.** Determine policy when multiple rules match; record remaining ambiguous cases.
10. **Cross-check sources.** Compare the table against requirements, contracts, state models, and acceptance criteria.
11. **Clarify and revise model.** Modify actions or precedence only after confirmation from an authorized owner.
12. **Generate tests and re-review.** Create tests for normal rules, resolved gaps, conflicts, precedence, and side effects.

Do not skip the re-check step after fixing. A new rule can fill a gap yet introduce overlap with another rule.

## 7. End-to-end example: reviewing a course enrollment decision table

Suppose an online learning platform determines enrollment results based on four conditions:

| ID | Condition | Values |
|---|---|---|
| C1 | Is registration window open? | Y / N |
| C2 | Has learner completed prerequisites? | Y / N |
| C3 | Does course have seats available? | Y / N |
| C4 | Does course allow waitlist? | Y / N |

The example scope assumes the user is authenticated, the course exists, and input data is valid. The table decides only one primary outcome for an enrollment request. Audit logging is handled under a separate rule and is not treated as an enrollment action.

Possible actions:

- A1: Create an enrollment record in Enrolled status.
- A2: Create an entry in the waitlist.
- A3: Reject because registration is closed.
- A4: Reject because prerequisites are incomplete.
- A5: Reject because course is full and has no waitlist.

### 7.1. Problematic draft table

The team initially creates the following table:

| Condition / Action | R1 | R2 | R3 | R4 | R5 | R6 | R7 |
|---|---:|---:|---:|---:|---:|---:|---:|
| C1: Registration open | Y | Y | Y | N | Y | Y | Y |
| C2: Prerequisites met | Y | Y | Y | - | N | N | - |
| C3: Seats available | Y | N | N | - | Y | N | N |
| C4: Waitlist enabled | - | Y | N | - | - | Y | Y |
| **A1: Create enrollment** | Y | N | N | N | N | N | N |
| **A2: Create waitlist entry** | N | Y | N | N | N | N | Y |
| **A3: Reject: registration closed** | N | N | N | Y | N | N | N |
| **A4: Reject: missing prerequisites** | N | N | N | N | Y | Y | N |
| **A5: Reject: course full** | N | N | Y | N | N | N | N |

This draft table has three issues that need resolution.

### 7.2. Issue 1: missing rule

Consider the combination:

- C1 = Y: registration is open.
- C2 = N: learner has not completed prerequisites.
- C3 = N: course has no seats left.
- C4 = N: waitlist is disabled.

This combination matches none of R1 through R7. One cannot conclude the system will automatically reject just because that action seems sensible. The rule must be confirmed: when a learner is ineligible and the course is also full, which reason is the primary outcome? If the system returns only one reason, precedence order may be needed. If the system returns all reasons, the output action must allow multiple reasons.

### 7.3. Issue 2: two overlapping and conflicting rules

Consider the combination C1 = Y, C2 = N, C3 = N, C4 = Y:

- R6 matches and requires A4: reject for missing prerequisites.
- R7 also matches and requires A2: create waitlist entry.

These two actions may conflict under enrollment policy. May a learner who lacks prerequisites join the waitlist? If not, R6 must win; if yes, rule R7 must be constrained or the prerequisite-rejection action must change. Do not decide yourself merely based on R6 having more specific conditions.

### 7.4. Issue 3: unclear precedence order

R4 uses C1 = N and ignores the remaining conditions. That implies registration closed decides the outcome before all other conditions. However, the table does not specify whether this is a precedence policy or merely a reduction.

If the system must return all rejection reasons, a learner who both lacks prerequisites and submits a request after registration closes could receive two reasons. If the system returns only one reason, it must be known which reason comes first. Behavior must be confirmed before treating dashes as don't care.

### 7.5. Clarifying policy with the business owner

In the example, the product owner confirms:

1. Registration closed is always the primary rejection reason; other conditions do not change the enrollment decision outcome.
2. Learners who have not completed prerequisites may not enroll or join the waitlist.
3. Only eligible learners may be placed on the waitlist when full and waitlist policy is enabled.
4. When seats are available and the learner is eligible, create enrollment.
5. When full, the learner is eligible, and waitlist is disabled, reject because full.

These are hypothetical decisions for this learning example. In a real project, record the confirmer, source, and policy version.

### 7.6. Revised table

| Condition / Action | R1 | R2 | R3 | R4 | R5 |
|---|---:|---:|---:|---:|---:|
| C1: Registration open | N | Y | Y | Y | Y |
| C2: Prerequisites met | - | N | Y | Y | Y |
| C3: Seats available | - | - | Y | N | N |
| C4: Waitlist enabled | - | - | - | Y | N |
| **A1: Create enrollment** | N | N | Y | N | N |
| **A2: Create waitlist entry** | N | N | N | Y | N |
| **A3: Reject: registration closed** | Y | N | N | N | N |
| **A4: Reject: missing prerequisites** | N | Y | N | N | N |
| **A5: Reject: course full** | N | N | N | N | Y |

The revised table has non-overlapping rules and covers every binary combination in scope:

- C1 = N: R1 applies to all values of C2, C3, and C4.
- C1 = Y, C2 = N: R2 applies to all values of C3 and C4.
- C1 = Y, C2 = Y, C3 = Y: R3 applies to both values of C4.
- C1 = Y, C2 = Y, C3 = N, C4 = Y: R4 applies.
- C1 = Y, C2 = Y, C3 = N, C4 = N: R5 applies.

With four binary conditions, there are 2^4 = 16 combinations. R1 covers 8 combinations, R2 covers 4, R3 covers 2, R4 covers 1, and R5 covers 1. The total is 16. Every in-scope combination matches exactly one rule.

Using dashes in R1, R2, and R3 is intentional: policy has confirmed that the remaining conditions do not alter the actions of the corresponding rules.

## 8. Generating test cases to verify gaps, overlaps, and precedence

After the table is confirmed, test cases are needed for each rule and the scenarios that previously caused issues. Do not test only the revised columns; retain data proving prior defects do not recur.

| Test ID | Condition combination | Expected rule | Result to verify |
|---|---|---|---|
| TC-DEC-001 | N, Y, Y, Y | R1 | Reject because registration closed; no enrollment or waitlist entry created |
| TC-DEC-002 | Y, N, N, Y | R2 | Reject for missing prerequisites; no waitlist entry created |
| TC-DEC-003 | Y, N, N, N | R2 | Reject for missing prerequisites; verify combination previously missing in draft table |
| TC-DEC-004 | Y, Y, Y, N | R3 | Create exactly one enrollment; C4 has no impact when seats are available |
| TC-DEC-005 | Y, Y, N, Y | R4 | Create exactly one waitlist entry |
| TC-DEC-006 | Y, Y, N, N | R5 | Reject because full; no enrollment or waitlist created |

TC-DEC-002 verifies that prerequisite rejection overrides the waitlist action. TC-DEC-003 verifies that the previously missing gap is handled. TC-DEC-001 verifies registration-closed precedence even when all other conditions are met. TC-DEC-004 verifies that the don't care mark on C4 aligns with policy.

### 8.1. Checking actions that must not occur

In every test, verify both actions that must occur and actions that must be absent. For example, TC-DEC-002 checks not only the error code but also:

- No enrollment record exists.
- No waitlist entry exists.
- Capacity is unchanged.
- No enrollment-succeeded event is emitted.
- A rejection audit record is written if audit policy requires it.

These assertions help catch cases where the system returns the right reason yet still leaves behind side effects from an overlapping rule.

### 8.2. Checking order when order takes effect

If the system executes by first match, create tests for the same combination while varying configuration order in the test environment if that configuration is permitted to change. Outcomes must follow the specified order or priority level. If order must not affect outcomes, the table must be designed so rules do not overlap or use another explicit resolution mechanism.

Do not test changing configuration order if the contract does not permit changes or if modifying configuration exceeds the testing scope. In that case, verify the configuration has the right order and test combinations that can match multiple rules.

## 9. Reviewing conflicts across multiple sources

A decision table may be internally consistent yet still contradict another requirement or contract. Cross-check:

| Source | Content to compare |
|---|---|
| Business requirements | Conditions, thresholds, exceptions, and user outcomes |
| Acceptance criteria | Concrete examples and pass criteria |
| Functional/API specification | Required fields, error codes, responses, and missing-data behavior |
| Event contract | Emitted events, emission conditions, and no-duplicate guarantees |
| State model | Valid states, permitted transitions, and invariants |
| Policy or regulations | Precedence order and exception cases |

If two sources conflict, do not automatically treat the newer document as authoritative unless the requirements management process specifies so. Clearly record:

- IDs and versions of both sources.
- Conflicting sentences or rules.
- Affected condition combinations.
- Differing behaviors each source is requiring.
- Impact on test cases and data.
- Authorized person who needs to confirm.

Once a decision is reached, update the table, examples, test cases, and traceability matrix in sync. If no decision is available yet, mark an open question and do not use an unapproved assumption as an official oracle.

## 10. Checking the table after reduction

Reducing a table with don't care marks can make it easier to read, yet it can also hide gaps or conflicts. After each merge:

1. Expand reduced rules back into concrete combinations.
2. Compare the action sets before and after merging.
3. Check combinations covered by other rules.
4. Check whether any general rule creates new overlap.
5. Confirm all actions and reasons are preserved.
6. Re-run tests for boundaries and affected combinations.

For example, merging two rules is valid only if both values of the omitted condition lead to the same result. If one value requires sending an extra reason or producing a different side effect, they cannot be merged into one rule with a dash.

### 10.1. Do not use don't care to hide gaps

If the action for a condition value is unknown, do not enter a dash to make the table look complete. This symbol is an assertion that the value does not affect the action. When evidence or a decision is lacking, record an open question.

Similarly, do not mark a combination as impossible just to reduce columns. Confirmed constraints or invariants are required.

## 11. Prioritizing testing by impact

When a table has many rules, not every issue carries the same level of risk. Prioritize reviewing and testing scenarios that can cause:

- Granting or denying permissions erroneously.
- Incorrect charging, refunding, or fee calculation.
- Duplicate data creation or data loss.
- Exceeding capacity or breaking invariants.
- Bypassing security or eligibility conditions.
- Invalid state transitions.
- Sending notifications or events causing cascading effects.

A gap in certificate-issuance rules can grant improper benefits. An overlap between prerequisites and waitlist can let an ineligible learner enroll. These issues must be clarified before release, even if they are rare.

Likelihood and impact scores can be used for ranking, but do not let an aggregate score mask severe security, financial, or data conflicts. Record prioritization rationale and remaining risk if a combination cannot yet be tested.

## 12. Decision table issue logging template

When an issue is discovered, record it using this template:

| Field | Content to record |
|---|---|
| Issue ID | Unique identifier |
| Table / Decision | Name of the feature or table under review |
| Condition combination | Exact values causing the issue |
| Issue type | Missing rule, overlap, conflict, duplicate, unclear precedence, or conflicting sources |
| Related rules | IDs of matching columns or rules |
| Differing actions | Outcomes each rule is requiring |
| Source evidence | Document, version, section, or decision |
| Question to confirm | Specific question for the owner |
| Test impact | Affected test cases, oracle, or data |
| Decision owner and status | Owner, deadline, and final decision |

Example log entry:

| Field | Example |
|---|---|
| Issue ID | DEC-ISSUE-02 |
| Table / Decision | Course enrollment |
| Combination | C1=Y, C2=N, C3=N, C4=Y |
| Issue type | Conflicting overlap |
| Related rules | R6 and R7 |
| Differing actions | R6 rejects for missing prerequisites; R7 adds to waitlist |
| Question to confirm | May a learner who has not completed prerequisites join the waitlist? |
| Test impact | Cannot finalize oracle for TC-DEC-002 yet |
| Status | Waiting for business owner confirmation |

This template ensures issues are resolved accountably and prevents test authors from inventing business rules themselves.

## 13. Review checklist before finalizing a decision table

- [ ] Decision scope, actors, and evaluation timing are clear.
- [ ] Each condition has a specific definition and value domain.
- [ ] Theoretical combination count has been calculated.
- [ ] Impossible combinations have confirmed justification.
- [ ] No valid combination is missing a rule.
- [ ] Duplicate or subsuming rules have been examined.
- [ ] All overlaps have compatible actions or clear precedence mechanisms.
- [ ] No mutually exclusive actions are unintentionally applied together.
- [ ] Don't care notation is used only when the condition truly does not affect the outcome.
- [ ] First match, priority, or specificity order is described if in effect.
- [ ] Primary actions, side effects, and returned reasons are defined.
- [ ] The table has been cross-checked against requirements, contracts, and state models.
- [ ] Unresolved issues have clear owners and statuses.
- [ ] Test cases cover rules, previously detected gaps, and precedence scenarios.
- [ ] After reduction, the table has been expanded and re-checked.

## Conclusion

Reviewing a decision table is a necessary step before using it to generate test cases. Designers must look for valid combinations lacking rules, impossible combinations lacking justification, duplicate or overlapping rules, and conflicting actions. When multiple rules match simultaneously, precedence order or action-combination rules must be explicitly confirmed. After the business owner resolves the questions, update the table, recheck all combinations, and create test cases for both expected outcomes and disallowed actions. As a result, the decision table becomes a deterministic, consistent, and traceable basis for testing.