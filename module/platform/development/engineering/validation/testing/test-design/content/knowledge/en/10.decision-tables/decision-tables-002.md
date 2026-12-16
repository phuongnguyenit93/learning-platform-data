# Listing Conditions, Value Domains, and Corresponding Actions

A decision table helps describe system behavior when the outcome depends on multiple conditions simultaneously. To build a verifiable table, it is first necessary to list the **conditions**, define the **value domain** of each condition, and specify the **actions** corresponding to each combination. Each rule column in the table represents a situation; the condition rows indicate the characteristics of that situation, while the action rows indicate what the system must do.

Within **VALIDATION_TESTING_TEST_DESIGN**, accurately listing conditions, value domains, and actions is the foundation for turning business rules into test cases. Decision tables are especially useful when a decision is influenced by multiple factors such as user role, account status, amount, deadline, product type, or usage history. They help uncover unspecified combinations, conflicting actions, and omitted business branches.

## 1. Structure of a decision table

A decision table usually has four parts:

1. **Conditions:** factors that affect the decision.
2. **Condition values (value domains):** the values or value groups that each condition can take.
3. **Rules:** columns representing combinations of condition values.
4. **Actions:** the responses or processing required for each rule.

For example, a report-access feature may depend on account status, role, and multi-factor verification. Reduced decision table:

| Condition / Action | R1 | R2 | R3 | R4 |
|---|---|---|---|---|
| Is account active? | No | Yes | Yes | Yes |
| Does user have report-view permission? | – | No | Yes | Yes |
| Multi-factor verification succeeded? | – | – | No | Yes |
| **Deny access** | Yes | Yes | Yes | No |
| **Allow viewing report** | No | No | No | Yes |

Each column is a rule. R1 denies because the account is inactive; R2 denies due to missing permission; R3 denies because multi-factor verification has not been completed; R4 allows access when all three conditions are met. The **–** symbol means the value of that condition does not affect the action in the corresponding rule; this is a don't care value, not a missing value.

This table helps designers see what needs to be tested: not only the permitted case but also the rejection reasons. When converted into test cases, each rule needs concrete data and expected results.

## 2. Listing conditions affecting the decision

A condition is a factor whose value can change an action or outcome. When reading requirements, look for words and structures expressing conditional relationships such as "if", "when", "unless", "only when", "and", "or", "before", and "in case".

### 2.1. Finding conditions from business rules

Suppose a rule is described as:

> A logged-in customer can apply a voucher when the voucher is active, the account belongs to the GOLD or PLATINUM tier, the eligible merchandise subtotal is at least 500,000 VND, and the account has not used the voucher yet.

The following conditions can be extracted:

- Is the customer logged in?
- Is the voucher active and still valid?
- Does the customer tier belong to the allowed group?
- Does the merchandise subtotal reach the threshold?
- Has the account not used the voucher yet?

Each condition should describe a factor determinable from data, state, or context. Avoid combining multiple independent factors into a single row if they can produce different outcomes. For example, "valid voucher" may need to be split into active status and not expired if those two factors are handled differently.

### 2.2. Keeping conditions sufficiently specific and independent

Conditions should have short names, clear meanings, and an identified source. Example:

| ID | Condition | Data source |
|---|---|---|
| C1 | Customer is logged in | Session or token |
| C2 | Voucher is active | Voucher status |
| C3 | Customer belongs to allowed tier | Membership profile |
| C4 | Eligible merchandise amount meets threshold | Subtotal calculated per rule |
| C5 | Account has not used the voucher | Voucher redemption history |

A condition may be calculated from multiple fields. For instance, "merchandise amount meets threshold" is determined from line items, prices, quantities, and exclusion rules. In the decision table, this derived condition can be used to keep the table readable; the test case still needs to record the input data that produces that value.

### 2.3. Avoiding duplicate or non-impacting conditions

Two duplicate conditions can bloat the table and create meaningless combinations. If C1 is "account is active" and C2 is "account is not locked", determine whether they are truly independent or whether one implies the other.

Conversely, do not drop a condition just because it rarely changes the outcome in the current example. If a condition can change the action in another situation, it must be represented. The goal is to model the rule accurately, not to create the shortest table by dropping logic.

## 3. Defining value domains for each condition

After listing conditions, determine what values each condition can take. Value domains must be clear enough that cases can be classified without unintended overlap or gaps.

### 3.1. Boolean conditions

A Boolean condition has two values:

- Yes / No.
- True / False.
- Verified / Unverified.
- Active / Inactive.

Example:

| Condition | Value domain |
|---|---|
| Is user logged in? | Yes, No |
| Has voucher expired? | Yes, No |
| Is product still allowed for sale? | Yes, No |

Use Boolean only when two values are genuinely sufficient to describe the decision. If a status has multiple cases such as **DRAFT**, **ACTIVE**, **EXPIRED**, and **DISABLED**, merging them all into "valid/invalid" can lose important differences.

### 3.2. Conditions with multiple discrete values

A condition may take multiple enumerated values:

| Condition | Value domain |
|---|---|
| Membership tier | BRONZE, SILVER, GOLD, PLATINUM |
| Order status | PENDING_PAYMENT, CONFIRMED, CANCELLED, EXPIRED |
| Payment method | CARD, BANK_TRANSFER, CASH |
| Account type | PERSONAL, BUSINESS, ADMIN |

When the action is identical for several values, they can be grouped into one partition if requirements confirm they have the same handling. For example, the condition "eligible tier" might have two values, **GOLD_OR_PLATINUM** and **OTHER**. If the system returns different messages for BRONZE and SILVER, keep the values separate.

### 3.3. Interval or threshold conditions

Numeric conditions are usually divided into non-overlapping intervals:

| Condition | Illustrative value domain |
|---|---|
| Merchandise subtotal | Under 500,000; from 500,000 to under 1,000,000; 1,000,000 and above |
| Quantity | Less than 1; from 1 to 99; greater than 99 |
| Age | Under 18; from 18 to 65; over 65 |

Clearly determine whether boundaries are inclusive. The intervals "under 500,000" and "500,000 and above" do not overlap and leave no gap once the data unit is defined. In contrast, "500,000 or less" combined with "500,000 and above" puts the value 500,000 in both domains.

When a condition has thresholds, combine boundary value analysis to choose data just below, right at, and just above the threshold. The decision table shows combinations of conditions; BVA helps pick representative values for each domain.

### 3.4. State or time-based conditions

States and time often have multiple domains:

- Voucher: unissued, active, expired, disabled.
- Order: pending, confirmed, cancelled, completed.
- Timing: before deadline, at deadline, after deadline.
- Login session: valid, just expired, revoked.

If a state can transition, clarify whether the decision table describes a decision at one specific state or spans multiple states. When actions depend on both current state and event, combine the decision table with state transition testing.

### 3.5. Value domains must be complete and mutually exclusive

A good set of value domains should meet two requirements:

- **Complete:** every value within the business scope is classified.
- **Mutually exclusive:** a single value does not belong to multiple domains simultaneously, unless rules allow precedence or multi-label classification.

For example, if the merchandise subtotal can be negative due to adjustments, the domain "under 500,000" includes negative values. If the business does not allow negative amounts, there must be a separate valid-data condition before evaluating the threshold. Do not leave a value outside all domains without explanation.

## 4. Identifying corresponding actions

Actions describe what the system must perform when a condition combination occurs. An action can be returning a response, changing state, recording data, sending a notification, or rejecting an operation.

### 4.1. Listing observable actions

For applying a voucher, actions may include:

- Accept the voucher.
- Calculate and apply the discount amount.
- Reject the voucher.
- Return the appropriate error code and message.
- Record the voucher redemption.
- Keep the total unchanged if rejected.
- Write an audit log per policy.

Distinguish business actions from response information. "Return an error code" and "do not record a redemption" are two distinct outcomes; an API could return the right error yet still erroneously create a redemption record. Therefore, the table can have multiple action rows to fully describe the outcome.

### 4.2. Identifying actions that can occur concurrently

A rule can trigger multiple actions. For example, when applying a voucher succeeds, the system calculates the discount, records the usage, and returns the result to the user. The table must represent all of those actions.

| Action | Result to verify |
|---|---|
| A1: Accept voucher | Response indicates voucher is applied |
| A2: Calculate discount | Discount amount matches rate and cap |
| A3: Record usage | Exactly one usage record exists |
| A4: Return error | Error code and details are correct when rejected |
| A5: Keep order unchanged | Total and usage history are unchanged when rejected |

Not all actions are mutually exclusive. When accepting a voucher, A1, A2, and A3 can occur together. When rejecting, A4 occurs and A5 must be guaranteed. The decision table needs to express these relationships rather than forcing every rule to have only one action.

### 4.3. Distinguishing mandatory, prohibited, and optional actions

For each rule, record:

- Actions that must occur.
- Actions that must not occur.
- Actions that occur only if an auxiliary condition is satisfied.
- Actions allowed but not mandatory under the contract.

You can use **X** for an action that must be executed and leave the cell blank for an action not triggered in the rule. If it is necessary to distinguish "not allowed" from "not specified", clearly denote it with a note or a separate symbol according to team convention. Do not use blank cells to hide an action that has not yet been determined.

## 5. Creating rules from condition combinations

Each rule is a combination of condition values along with its corresponding set of actions. How the table is constructed depends on the number and types of value domains.

### 5.1. Listing full combinations

With n independent Boolean conditions, the maximum number of combinations is:

\[
2^n
\]

For example, three Boolean conditions have at most 8 combinations. If there are four conditions, at most 16 combinations. For multi-value conditions, the maximum number of combinations is the product of the number of values for each condition.

If there are three conditions with domains of 2, 3, and 2 values respectively, the maximum number of combinations is:

\[
2 \times 3 \times 2 = 12
\]

This is the theoretical number of combinations before considering dependency constraints or impossible combinations. Not every project needs to test all of them; however, there must be a clear coverage criterion and an explanation of which combinations are excluded.

### 5.2. Excluding impossible combinations with justification

Some combinations cannot exist due to data or state rules. For example, an uncreated order cannot have **CONFIRMED** status; a **DRAFT** voucher cannot simultaneously have an issued timestamp if the data model does not allow it.

Exclude a combination only when there is justification in the requirements or data model. Clearly document the reason so reviewers know it is a confirmed impossible combination, not a forgotten case.

### 5.3. Using don't care values

The **–** symbol or an equivalent notation can be used when a condition's value does not affect the action in a rule. For example, if an inactive account denies access regardless of role and MFA status, the latter two conditions can be don't care in that rule.

Do not use don't care solely to make the table shorter. If a condition can change an error code, message, state, or side effect, it is not don't care for the outcome being described.

Also distinguish:

- **Don't care:** every value of the condition leads to the same action in that rule.
- **Infeasible:** the combination cannot occur according to confirmed constraints.
- **Unknown:** requirements do not specify it or there is not enough information yet.
- **Not applicable:** the condition has no meaning in a specific context.

Do not merge these four concepts into a single dash. If requirements are unclear, record a question that needs confirmation.

## 6. Process for building a decision table

The following process can be applied when turning requirements into a testable table.

### Step 1: Define the decision scope

Record the feature or business decision being modeled, the actors, the starting point, and the observable outcomes. Avoid building an overly broad table that spans multiple unrelated independent decisions.

### Step 2: Extract conditions

Read requirements, business rules, acceptance criteria, and API descriptions. List every factor that can change an action. Separate independent conditions and identify the data source of each condition.

### Step 3: Define value domains

For each condition, record all possible in-scope values. For numbers and time, define intervals, boundaries, and units. For states, list relevant states. Check whether domains are complete and mutually exclusive.

### Step 4: List actions

Record direct outcomes and side effects to verify: accept, reject, error code, calculation, state change, data persistence, event emission, or preserving existing data.

### Step 5: Create the rules

List condition combinations according to the selected coverage criterion. Each column must represent a clear situation. Mark infeasible combinations with justified notes; use don't care when a value truly has no impact.

### Step 6: Check consistency and completeness

Review for duplicate rules, missing actions, conflicting actions, or unhandled combinations. Check whether each condition and each value domain is used in at least one appropriate rule.

### Step 7: Convert rules into test cases

Each rule needs one or more test cases with data, preconditions, execution steps, and expected results. If a domain has numeric intervals, use BVA to pick representatives. If there are states, combine state transition testing. Link test cases to Requirement IDs and Rule IDs for traceability.

## 7. Complete example: voucher application eligibility decision

Suppose the confirmed business requirements are:

- The customer must be logged in.
- The voucher must be in **ACTIVE** status and not expired.
- The customer tier must be **GOLD** or **PLATINUM**.
- The eligible merchandise subtotal must be at least 500,000 VND.
- The account has not used the voucher yet.
- When all conditions are met, discount 10% of the eligible merchandise amount, up to 100,000 VND.
- If one or more conditions are not met, the voucher is rejected and no redemption is recorded.

This is an illustrative example to demonstrate the method. Error codes, message priority order, and rounding rules must be defined separately if tests need to verify those details.

### 7.1. List of conditions and value domains

| ID | Condition | Value domain |
|---|---|---|
| C1 | Customer is logged in? | Yes, No |
| C2 | Voucher is active and not expired? | Yes, No |
| C3 | Customer tier is eligible? | Yes (GOLD/PLATINUM), No |
| C4 | Eligible merchandise amount meets threshold? | Yes (500,000 or more), No (under 500,000) |
| C5 | Account has not used the voucher? | Yes, No |

Combining active status and non-expiration into a single condition C2 is only appropriate when both lead to the exact same rejection action and error codes do not need to be distinguished. If requirements need to report "voucher not yet issued" and "voucher expired" separately, split C2 into more specific conditions or state domains.

### 7.2. Reduced decision table by rejection order

Rules can be represented in the validation order confirmed by the business. In this example, if an earlier condition fails, subsequent conditions do not change the rule's rejection action.

| Condition / Action | R1 | R2 | R3 | R4 | R5 | R6 |
|---|---|---|---|---|---|---|
| C1: Logged in? | No | Yes | Yes | Yes | Yes | Yes |
| C2: Voucher active and valid? | – | No | Yes | Yes | Yes | Yes |
| C3: Eligible tier? | – | – | No | Yes | Yes | Yes |
| C4: Merchandise meets threshold? | – | – | – | No | Yes | Yes |
| C5: Unused? | – | – | – | – | No | Yes |
| **A1: Reject application** | X | X | X | X | X |  |
| **A2: Apply voucher** |  |  |  |  |  | X |
| **A3: Calculate discount** |  |  |  |  |  | X |
| **A4: Record usage** |  |  |  |  |  | X |
| **A5: Keep usage state unchanged** | X | X | X | X | X |  |

This table has 6 rules representing in order: not logged in, voucher inactive/expired, ineligible tier, subtotal below threshold, already used, and all conditions valid. The **–** symbol indicates that subsequent conditions do not affect the rejection action in a rule where an earlier condition failed.

Note: the table above is valid only if the rejection order and skipping evaluation of later conditions have been confirmed. If the system must return all rejection reasons simultaneously, or if the priority message changes when multiple conditions fail together, a more detailed table must be built to describe those combinations.

### 7.3. Full combination table for four Boolean conditions

To test all combinations, the four business conditions after user authentication can be examined separately: voucher active, eligible tier, subtotal meets threshold, and account unused. Four Boolean conditions produce at most 16 combinations.

| Rule | Voucher active | Eligible tier | Meets threshold | Unused | Action |
|---|---|---|---|---|---|
| R01 | No | No | No | No | Reject |
| R02 | No | No | No | Yes | Reject |
| R03 | No | No | Yes | No | Reject |
| R04 | No | No | Yes | Yes | Reject |
| R05 | No | Yes | No | No | Reject |
| R06 | No | Yes | No | Yes | Reject |
| R07 | No | Yes | Yes | No | Reject |
| R08 | No | Yes | Yes | Yes | Reject |
| R09 | Yes | No | No | No | Reject |
| R10 | Yes | No | No | Yes | Reject |
| R11 | Yes | No | Yes | No | Reject |
| R12 | Yes | No | Yes | Yes | Reject |
| R13 | Yes | Yes | No | No | Reject |
| R14 | Yes | Yes | No | Yes | Reject |
| R15 | Yes | Yes | Yes | No | Reject |
| R16 | Yes | Yes | Yes | Yes | Apply voucher |

This full table shows that only one combination satisfying all four conditions gets the voucher applied. If only accept/reject actions need to be verified, it can be reduced using rules with don't care. If rejection reasons, message order, or side effects per combination need to be tested, one cannot rely solely on this binary result.

### 7.4. From rules to test cases

| Test Case ID | Rule | Representative data | Expected result |
|---|---|---|---|
| TC-VCH-01 | R1 | No login session | Reject; do not record usage |
| TC-VCH-02 | R2 | Voucher EXPIRED, other conditions valid | Reject; do not record usage |
| TC-VCH-03 | R3 | SILVER account, other conditions valid | Reject; do not record usage |
| TC-VCH-04 | R4 | Merchandise 499,999 VND, other conditions valid | Reject; do not record usage |
| TC-VCH-05 | R5 | Account has already used voucher | Reject; do not create second usage |
| TC-VCH-06 | R6 | GOLD, ACTIVE voucher, merchandise 700,000 VND, unused | Accept; discount 70,000 VND; record usage once |

For TC-VCH-04, BVA should be added for 499,999, 500,000, and 500,001 VND. For TC-VCH-02, **DRAFT**, **EXPIRED**, and **DISABLED** statuses can be tested separately if the system has these statuses and outcomes or error codes differ.

## 8. Multi-level value domain example: shipping fee calculation

Some decisions do not just have Yes/No conditions. Suppose the shipping fee is calculated by zone and order value:

- Zone outside service area: delivery orders are not accepted.
- Inner-city zone: free if order reaches 1,000,000 VND; if lower, fee is 30,000 VND.
- Suburban zone: free if order reaches 1,500,000 VND; if lower, fee is 50,000 VND.

Conditions can be listed:

| ID | Condition | Value domain |
|---|---|---|
| C1 | Delivery zone | Out of area, inner city, suburban |
| C2 | Order value | Below applicable threshold, at or above threshold |
| C3 | Zone threshold | 1,000,000 VND for inner city; 1,500,000 VND for suburban |

Decision table:

| Condition / Action | R1 | R2 | R3 | R4 | R5 |
|---|---|---|---|---|---|
| Zone | Out of area | Inner city | Inner city | Suburban | Suburban |
| Order meets zone threshold? | – | No | Yes | No | Yes |
| **Reject delivery** | X |  |  |  |  |
| **Charge 30,000 VND fee** |  | X |  |  |  |
| **Free shipping** |  |  | X |  | X |
| **Charge 50,000 VND fee** |  |  |  | X |  |

Condition C2 is interpreted according to the threshold of the corresponding zone. This is a derived condition, not a single fixed threshold used for all zones. When creating test data, both separate thresholds and boundary values just below, right at, and just above must be checked. If zones have additional types or promotion policies, expand the value domain or add corresponding conditions.

## 9. Reviewing decision table quality

A decision table may look complete yet still contain modeling errors. Conditions, value domains, rules, and actions all need to be checked.

### 9.1. Completeness

- Have all relevant conditions been listed?
- Does each condition have a complete in-scope value domain?
- Is there any valid combination without a rule?
- Have any important boundary cases or states been omitted?
- Are there any error branches, rejections, or side effects not yet described?

Completeness does not necessarily mean listing every theoretical combination. If reduced coverage is chosen, state the criteria and demonstrate that the remaining rules are covered or out of scope.

### 9.2. Consistency

- Is any combination assigned two conflicting actions?
- Do two rules have identical conditions but different actions?
- Is any mandatory action missing in a rule?
- Does don't care truly have no impact on the outcome?
- Do value domains overlap or leave unintended gaps?

If two rules share identical conditions but have different actions, the table is inconsistent or missing a distinguishing condition. Return to the requirements to determine the correct rule.

### 9.3. Feasibility

A combination may be impossible in the system, but there must be a clear reason. For example, order statuses **CANCELLED** and **CONFIRMED** may be mutually exclusive. If there is no constraint in the requirements or data model, do not exclude a combination merely because it is rare.

### 9.4. Traceability

Each condition and action should link to a source requirement or rule. Each rule column selected for testing should have a stable Rule ID. Test cases must reference the Rule ID and the data used to trigger the rule.

Example:

| Requirement ID | Condition ID | Rule ID | Test Case ID | Evidence |
|---|---|---|---|---|
| BR-VCH-01 | C1–C5 | R6 | TC-VCH-06 | API response, discount amount, redemption record |
| BR-VCH-02 | C4 | R4 | TC-VCH-04 | Merchandise amount, error code, usage history |
| BR-SHIP-01 | C1–C3 | R2–R5 | TC-SHIP-01 to 04 | Zone, shipping fee, total amount |

This linkage helps identify untested requirements, rules affected when requirements change, and regression tests to run after bug fixes.

## 10. Converting decision tables into test cases

A rule column does not always correspond one-to-one with a single test case. One rule may need multiple test cases to verify representative values or boundary values within a domain. Conversely, one test case can verify multiple actions if they belong to the same scenario and results remain easy to diagnose.

For each selected rule:

1. Assign a Rule ID.
2. Determine input data to produce the exact value of each condition.
3. Record preconditions and background state.
4. Execute the action that triggers the decision.
5. Verify all mandatory actions.
6. Verify prohibited actions do not occur.
7. Save evidence and link Requirement ID.

For example, for voucher rule R6, the test must verify the acceptance response, the discount amount, the post-discount total state, and that the usage record is created exactly once. Checking only the "applied successfully" message is not enough to prove the remaining actions are correct.

### 10.1. Rule coverage and condition coverage

These two measures answer different questions:

- **Rule coverage:** has each selected rule in the table been executed at least once?
- **Condition coverage:** has each condition and its values been tested?

A test suite may achieve rule coverage for a reduced table without having tested every value of a multi-value domain. Conversely, each condition may be tested true/false individually while an important combination still has not been executed.

When reporting, state the criterion clearly. If the table has 6 rules and 5 rules have run, report 5/6 rules. Do not write "100% decision coverage" if each condition was only tested once.

### 10.2. Controlled rule reduction

A table can be reduced by:

- Merging values that lead to the same action when requirements confirm they are equivalent.
- Using don't care for conditions that have no impact in that rule.
- Excluding infeasible combinations with justification.
- Choosing risk-based coverage criteria instead of all combinations when appropriate.

After reducing, re-review to ensure no branch with a different action, error code, or side effect was lost. A shorter table is only better if it preserves the business meaning.

## 11. Common mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Listing overly generic conditions | Unable to determine data and branches to test | Split into independent, observable factors |
| Incomplete value domains | Values are left unclassified | Check the entire range and exceptions |
| Overlapping domains | One value can fall into multiple rules | Define intervals and inclusive boundaries clearly |
| Merging distinct states into Yes/No | Loses differences in actions or error codes | Keep separate state domains when needed |
| Using don't care arbitrarily | Skips a condition that actually changes the outcome | Use only when all values yield the same action |
| Not listing side effects | Table only describes responses and omits data changes | Add action rows for persistence, updates, and events |
| Dropping combinations without justification | May miss defects in valid branches | Record infeasibility reasons or include in test scope |
| Testing only one success rule | Misses rejection and exception branches | Create tests for rules carrying risk |
| Confusing condition coverage with rule coverage | Overstates coverage in reports | Track the two criteria separately |
| Not linking Rule IDs to test cases | Difficult to trace when requirements change | Use stable IDs for requirements, conditions, rules, and tests |

## 12. Decision table documentation template

The following structure can be used in requirements documents or test management tools:

| Field | Content |
|---|---|
| Decision ID | ID of the decision or feature being modeled |
| Requirement ID | Source requirement |
| Decision scope | Scope and decision boundaries |
| Condition ID / Name | ID and name of the condition |
| Condition domain | Value domain, unit, intervals, and boundaries |
| Rule ID | ID of each condition combination |
| Condition entries | Value of each condition in the rule |
| Action ID / Name | ID and name of the action |
| Action entry | Mandatory, prohibited, or conditional action |
| Infeasible combinations | Impossible combinations and justification |
| Don't-care rationale | Reason why the condition has no impact |
| Test Case ID | Test case verifying the rule |
| Evidence | API result, data, state, log, or event |

This template helps reviewers verify which requirement the table was built from, what each value domain means, and which test verified each rule.

## 13. Checklist before finalizing a decision table

**Conditions**
- Have all factors that can change the decision been identified?
- Do conditions have clear names, data sources, and specific scope?
- Are there any duplicate conditions or overly merged conditions?

**Value domains**
- Does each condition have a complete value domain?
- Are domains mutually exclusive without omitting unexpected values?
- Are boundaries, units, states, and default values clear?
- Is BVA needed for numeric or time thresholds?

**Rules and actions**
- Does each column have a clear condition combination?
- Do impossible combinations have justification?
- Does don't care truly have no impact on actions?
- Have mandatory actions, prohibited actions, and side effects been listed?
- Are there conflicting actions or duplicate rules?

**Tests and traceability**
- Does each in-scope rule have a corresponding test case?
- Are rule coverage and condition coverage tracked separately?
- Do test cases have data, preconditions, expected results, and evidence?
- Can Requirement ID, Condition ID, Rule ID, and Test Case ID be traced to each other?

## 14. Conclusion

A good decision table starts with a clear list of conditions, complete value domains, and specifically described actions. Conditions indicate which factors govern the decision; value domains define the possible cases; rules combine the values; actions describe the responses and changes the system must carry out.

By checking completeness, consistency, and feasibility of combinations, decision tables help uncover missed branches, conflicting rules, and unclear requirements. Linking each rule to test cases, data, and execution evidence helps the team turn business logic into a traceable test suite and evaluate meaningful coverage.