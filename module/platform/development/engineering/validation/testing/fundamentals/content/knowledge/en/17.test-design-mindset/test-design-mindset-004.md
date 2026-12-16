# Decision Tables for Multi-Condition Business Rules

> **Chapter:** Test Design Mindset  
> **Module:** VALIDATION_TESTING_FUNDAMENTALS — builds software testing foundations from distinguishing error, defect, and failure to verification, validation, test levels, and test types; designing test cases, preparing data and environments, choosing manual or automated testing, logging defects, and evaluating risk-based coverage.

## 1. Why Do We Need Decision Tables?

An online store applies promo codes based on three conditions:
- Is the promo code valid?
- Does the cart subtotal reach the minimum threshold?
- Does the customer belong to the eligible tier?

If you only test a single successful case, the team does not know how the system behaves when the code is invalid, the cart fails to meet the threshold, or the customer is ineligible. If each tester combines conditions in their own way, combinations may be missed or yield inconsistent expected results.

A **decision table** is a test design technique that represents condition combinations and their corresponding actions/outcomes. Each rule column describes an input combination and the required result. This technique is especially helpful when business logic involves multiple interacting conditions, precedence rules, or multiple distinct outcomes.

Decision tables help:
- Clarify business rules and ambiguous conditions.
- Identify missing, conflicting, or impossible combinations.
- Produce test cases systematically instead of picking random examples.
- Evaluate coverage by rules and condition combinations.
- Align product owners, business analysts, developers, and QA around a shared representation.

### Learning Objectives

After this lesson, learners can:
- Explain the structure of a decision table and the meaning of each component.
- Convert business rules into conditions, actions, and rule columns.
- Distinguish condition values, action values, and the "don't care" symbol.
- Build full tables and collapse tables without losing rules.
- Identify invalid, impossible, or unspecified combinations.
- Turn each rule into test cases with clear data and expected results.
- Evaluate rule coverage and condition-combination coverage using the right denominator.
- Choose coverage levels suited to risk and maintain the table when requirements change.

## 2. When Should You Use a Decision Table?

Use a decision table when outcomes depend on multiple combined conditions, such as:
- Applying promo codes by customer tier, order value, and region.
- Approving transactions by limit, role, and verification state.
- Calculating shipping fees by zone, weight, and free-shipping plan.
- Permitting login by password, MFA, account state, and device.
- Issuing refunds by payment state, deadline, and service usage state.
- Deciding access rights by role, resource, and ownership state.

You do not need a decision table for every problem. When there is only one simple condition or behavior depends primarily on state sequences over time, a decision table may not be the best representation. You can combine it with equivalence partitioning, boundary value analysis, or state transition testing.

### 2.1. Signs a Decision Table Is Helpful

- Two or more conditions jointly affect the outcome.
- One condition changes the meaning or relevance of another condition.
- Business logic involves precedence rules, exceptions, or mutual exclusions.
- The team frequently debates expected results for combined scenarios.
- Defect history shows bugs occur in combined branches rather than individual conditions alone.

## 3. Structure of a Decision Table

A standard decision table usually has four parts:

1. **Condition stubs:** list of conditions to evaluate.
2. **Condition entries:** values of each condition in each rule.
3. **Action stubs:** list of possible actions or outcomes.
4. **Action entries:** which actions execute in each rule.

Each rule column represents one combination of conditions.

General structure example:

| Component | Rule 1 | Rule 2 | Rule 3 |
|---|---|---|---|
| **Condition A** | Yes | Yes | No |
| **Condition B** | Yes | No | — |
| **Condition C** | No | Yes | — |
| **Action X** | Execute | No | No |
| **Action Y** | No | Execute | Execute |

The symbol "—" means that condition's value does not affect the rule's outcome in that column. It does not mean false or missing data. Document the convention clearly in the table notes.

### 3.1. Conditions and Actions Are Different

- **Conditions** describe inputs or states evaluated by the system.
- **Actions** describe the outcomes the system must execute if the rule is satisfied.

Examples:
- Condition: is the account active?
- Condition: is the password correct?
- Condition: is MFA valid?
- Action: allow login.
- Action: reject login.
- Action: require additional verification.

Do not put actions into condition rows or vice versa. Clear separation makes tables easy to review and translate into tests.

## 4. Identifying Conditions from Business Rules

The first step is not drawing columns immediately. Read the rules and identify the factors that genuinely change the decision.

For promo codes:
- C1: Does the code exist and remain valid?
- C2: Does the cart subtotal meet the minimum threshold?
- C3: Does the customer belong to the eligible membership tier?

Conditions should:
- Have clear definitions.
- Be determinable from data or state.
- Avoid mixing multiple questions into one condition if they can produce different outcomes.
- Have an approved scope and rule source.

### 4.1. Splitting Compound Conditions

Avoid writing overly broad conditions:

> "Is the customer eligible for the promotion?"

This question may bundle code validity, minimum amount, customer tier, region, effective dates, and usage limits. If the result fails, it is hard to tell which factor caused it.

Split into independent conditions if each factor can alter the decision:
- Code valid?
- Order meets minimum?
- Customer in eligible tier?
- Region within campaign scope?
- Code has remaining uses?

Do not split mechanically if factors are always evaluated as one unit with no distinct rules. Balance analytical clarity against complexity.

### 4.2. Conditions Must Have Clear Value Domains

Conditions can be:
- Boolean: Yes/No.
- Multi-valued: Account state is ACTIVE, LOCKED, or PENDING.
- Numeric ranges: order total below, equal to, or above threshold.
- Value sets: region in supported list.
- Time conditions: before, at, or after expiration timestamp.

Before building the table, standardize value domains and define boundary rules. If "meets minimum" is unclear on whether an exact-threshold value counts, clarify the requirement before locking expected results.

## 5. Identifying Actions and Outcomes to Verify

After listing conditions, identify all important actions or outcomes the system can produce.

In the promo code example:
- A1: Apply discount amount.
- A2: Display invalid-code reason.
- A3: Display minimum-order-value requirement.
- A4: Display eligible-tier requirement message.

A single rule may trigger multiple actions simultaneously. For example, rejecting a code and recording an audit event may happen together. Therefore, do not assume every rule triggers only one action.

### 5.1. Distinguishing Displayed Outcomes from Side Effects

Expected results can include:
- API response.
- UI message.
- Data state.
- Transaction or side effect.
- Audit log.
- Emitted event/message.
- Access granted or denied.

If a test checks only the message "Invalid code" without checking the total amount, the system might still apply a discount erroneously. Choose actions and oracles by risk, not UI alone.

## 6. Complete Example: Promo Code Application Rules

### 6.1. Hypothetical Business Rules

A promotional campaign confirmed by the product owner states:
1. If the code is invalid or expired, reject and display the invalid-code reason.
2. If the code is valid but the order has not reached the minimum value, reject and display the required minimum.
3. If the code is valid and the order meets the minimum, but the customer is not in the eligible tier, reject and display the membership condition.
4. Only when all three conditions hold, apply the discount.

For illustration, assume the order threshold is 500,000 VND and the campaign applies only to Gold members. This is sample data; in real projects, values must come from approved policy.

### 6.2. Conditions and Actions

**Conditions**

- C1: Is the promo code valid and active?
- C2: Does the order subtotal reach at least 500,000 VND?
- C3: Is the customer a Gold member?

**Actions**

- A1: Apply discount.
- A2: Show invalid/expired code error.
- A3: Show minimum-amount requirement.
- A4: Show Gold-tier requirement.

### 6.3. Collapsed Decision Table

| Condition / Action | R1 | R2 | R3 | R4 |
|---|---:|---:|---:|---:|
| **C1. Code valid?** | No | Yes | Yes | Yes |
| **C2. Order meets minimum?** | — | No | Yes | Yes |
| **C3. Customer is Gold?** | — | — | No | Yes |
| **A1. Apply discount** | No | No | No | Yes |
| **A2. Report invalid code** | Yes | No | No | No |
| **A3. Report below minimum** | No | Yes | No | No |
| **A4. Report tier requirement** | No | No | Yes | No |

Explanation:
- R1: Code is invalid; remaining conditions do not alter the decision.
- R2: Code is valid but order lacks sufficient value; tier condition need not be evaluated to reject under the stated precedence order.
- R3: Code is valid, order meets value, customer is not Gold.
- R4: All three conditions satisfied; discount applied.

The collapsed table captures four distinguishable rules following decision precedence. The "—" means the condition does not affect the action in that rule. If business rules require displaying all rejection reasons simultaneously, the table must change to show multiple concurrent actions and must not use the precedence assumed here.

### 6.4. Full Table for Three Boolean Conditions

With three independent conditions, there are at most:

\[
2^3 = 8
\]

combinations. The full table explicitly shows all eight combinations:

| Rule | C1: Code valid | C2: Order meets minimum | C3: Gold | Outcome |
|---|---|---|---|---|
| F1 | No | No | No | A2 |
| F2 | No | No | Yes | A2 |
| F3 | No | Yes | No | A2 |
| F4 | No | Yes | Yes | A2 |
| F5 | Yes | No | No | A3 |
| F6 | Yes | No | Yes | A3 |
| F7 | Yes | Yes | No | A4 |
| F8 | Yes | Yes | Yes | A1 |

When combinations yield identical outcomes with certain irrelevant conditions, they can be collapsed into reduced rules. Reduction must preserve semantics and all actions requiring verification.

## 7. Converting a Decision Table into Test Cases

Each rule column can become one or more test cases. Before writing tests, define:
- Concrete data to establish the rule's conditions.
- Initial state.
- How to trigger the decision.
- Expected action.
- Oracle to verify actions and side effects.

Example for the promo code table:

| Test ID | Rule | Key data | Expected result |
|---|---|---|---|
| TC-PROMO-01 | R1 | Expired code; order 700,000; Gold customer | Reject code, report invalid code; no discount applied. |
| TC-PROMO-02 | R2 | Valid code; order 450,000; Gold customer | Reject, report 500,000 minimum needed; no discount applied. |
| TC-PROMO-03 | R3 | Valid code; order 700,000; Silver customer | Reject, report tier condition; no discount applied. |
| TC-PROMO-04 | R4 | Valid code; order 700,000; Gold customer | Apply correct discount; post-discount total matches rules. |

This gives one representative test per rule in the collapsed table. When proving every Boolean combination is required, use the full table and execute all eight combinations, or design the test set to match the defined coverage criterion.

### 7.1. Do Not Verify Only the Primary Action

For R4, do not verify only the message "Applied successfully." Check:
- Exact discount amount.
- Pre-discount and post-discount totals.
- Taxes/fees calculated per rules.
- Coupon usage recorded accurately.
- Not applied beyond usage limits or to wrong orders.
- Payment request uses the exact final amount.

For R1–R3, verify the system creates no promotional discount side effects.

## 8. Collapsing Tables and the "Don't Care" Symbol

Full tables grow rapidly as conditions increase. Collapsing tables reduces the number of rules to represent by merging columns that share identical actions and differ only in conditions that do not affect the outcome.

### 8.1. When Can Rules Be Merged?

Two rules can be merged if:
- Actions/results are identical.
- Differences lie in one or more conditions that do not change the decision.
- There is no requirement to distinguish those combinations separately.
- Merging does not hide a risk or audit obligation.

For instance, F1 and F2 in the full table both have C1 = No and action A2. They can collapse into R1 with C2 = — and C3 = —.

### 8.2. "Don't Care" Does Not Mean "Unknown"

The "—" symbol is valid only when a condition's value does not influence the action in that rule. It does not mean:
- Data was not collected.
- The condition was skipped due to time constraints.
- Any value is permitted by business rules.
- The condition can be ignored even if it creates other side effects.

If a condition is unclear, log a requirement clarification or mark it unknown; never use "—" to mask specification gaps.

### 8.3. Be Careful with Precedence Order

The collapsed promo code table prioritizes reporting an invalid code first, then checking minimum subtotal and membership tier. If the system must show multiple reasons simultaneously, rules must express all corresponding actions.

When business logic has precedence, specify:
- Which condition is evaluated first?
- Does the system stop on the first failure or aggregate multiple errors?
- Does any action always run even when another rule fails?
- Are any audit/notification side effects mandatory in all cases?

Do not infer precedence merely from table layout; precedence must come from confirmed rules.

## 9. Impossible, Invalid, and Unspecified Combinations

Not every mathematical combination can exist in a real system.

Examples:
- An account simultaneously ACTIVE and LOCKED if states are modeled as mutually exclusive.
- A cancelled order still pending payment if the state model forbids that combination.
- A non-member holding Gold tier if data definitions forbid it.

Distinguish:

| Combination type | Meaning | Handling |
|---|---|---|
| **Valid/possible** | Can occur per business rules and data. | Define expected result and test. |
| **Invalid/impossible** | Violates invariants or cannot be created in the system. | Document constraint; if reachable via API/import, test safe system handling. |
| **Unspecified/unknown** | Requirements do not specify the outcome. | Ask product/business to clarify before finalizing oracle. |
| **Not applicable** | Condition is irrelevant within the defined rule. | Use "—" with a clear reason. |

Do not delete invalid combinations from analysis without stating why. An API may accept bad data even when the UI blocks creating it; handling invalid data can be an important test.

## 10. Multi-Valued Conditions

Not all conditions are Boolean. Example account states:
- ACTIVE.
- LOCKED.
- PENDING_VERIFICATION.

Or delivery zones:
- INNER_CITY.
- OUTER_CITY.
- UNSUPPORTED.

Multiple values can be represented in one row:

| Condition / Action | R1 | R2 | R3 |
|---|---|---|---|
| Account state | ACTIVE | LOCKED | PENDING |
| Password correct? | Yes | — | Yes |
| A1: Allow login | Yes | No | No |
| A2: Report locked account | No | Yes | No |
| A3: Require verification | No | No | Yes |

Confirm whether a multi-valued condition has mutually exclusive values covering the entire domain. If an UNKNOWN state or null data can occur, decide clearly how it is handled.

### 10.1. Combining Multiple Value Domains

If 3 conditions have 3, 4, and 2 values respectively, the maximum full combination count is:

\[
3 \times 4 \times 2 = 24
\]

Do not apply $2^n$ when conditions are non-Boolean. Combination counts may shrink when mutual exclusion constraints or irrelevant values apply.

## 11. Combinatorial Explosion and Choosing Coverage Levels

With $n$ independent Boolean conditions, total combinations are:

\[
N = 2^n
\]

| Boolean conditions | Full combinations |
|---:|---:|
| 2 | 4 |
| 3 | 8 |
| 4 | 16 |
| 5 | 32 |
| 6 | 64 |
| 8 | 256 |
| 10 | 1,024 |

As condition counts grow, exhaustive testing can become costly. Yet do not collapse rules purely to reduce test counts without evaluating risk.

### 11.1. Common Coverage Levels

- **Rule coverage:** every rule in the table is executed at least once.
- **Condition coverage:** every condition takes each value to be tested (e.g., true and false).
- **Condition-combination coverage:** condition combinations execute according to a defined criterion; full combination coverage covers every valid combination.
- **Action coverage:** every important action/outcome is triggered at least once.

These criteria differ. Rule coverage on a collapsed table does not automatically imply full combination coverage of the full table.

### 11.2. Example Distinction

In the collapsed promo code table with four rules, running one test per rule achieves 100% rule coverage. Yet each rule with "—" spans multiple concrete combinations; running only one representative does not prove every full combination was tried.

For instance, R1 has C1 = No, C2 = —, C3 = —. A test using C2 = Yes, C3 = Yes has not tested C2 = No, C3 = No. If both conditions truly do not affect the action, full combination coverage may be unnecessary; however, that decision must be grounded in risk and specification.

### 11.3. Pairwise and Combination-Reduction Techniques

Pairwise testing selects tests so every pair of condition values is covered at least once. It helps when interactions are assumed primarily pairwise, but does not guarantee catching defects that emerge only when three or more conditions combine.

Consider:
- Pairwise/covering arrays.
- Risk-based selection.
- Equivalence partitioning.
- Boundary value analysis.
- Decision table reduction.
- Exploratory testing for hard-to-model interactions.

For payments, access control, or safety, if failure in a specific combination has severe consequences, test critical combinations exhaustively rather than relying on pairwise alone.

## 12. Combining Decision Tables with Equivalence Partitioning and BVA

Decision tables test **condition combinations**. Equivalence partitioning and boundary value analysis select representative data within each condition.

Example C2: order subtotal reaches at least 500,000 VND.
- Below-threshold partition: 0 to 499,999.
- At/above-threshold partition: 500,000 and above, if the rule is greater-than-or-equal-to.
- Boundary values: 499,999, 500,000, 500,001.

Rule R4 ("code valid, order meets minimum, Gold customer") may require multiple test datasets to check C2 boundaries:
- 500,000: must qualify.
- 499,999: does not qualify and falls into another rule.
- 500,001: must qualify.

You do not need to multiply every boundary value by every combination without reason. Choose combinations by risk, while ensuring values capable of flipping decisions are examined.

## 13. Selecting Data and Oracles for Each Rule

Each rule needs at least one concrete dataset and a verifiable expected result.

### 13.1. Illustrative Test Data Table

| Rule | Code | Order value | Customer tier | Result |
|---|---|---|---|---|
| R1 | Expired | 700,000 | Gold | Reject: invalid code |
| R2 | Valid | 450,000 | Gold | Reject: below minimum |
| R3 | Valid | 700,000 | Silver | Reject: ineligible tier |
| R4 | Valid | 700,000 | Gold | Apply discount |

Data should be isolated so tests do not affect one another. Expired codes need clear reference timestamps; do not share a single coupon that could run out of uses or be consumed by another test.

### 13.2. What Should the Oracle Verify?

- Which rule was selected.
- Which actions occurred and which did not.
- Correct message or response.
- Pre/post totals, taxes/fees, and currency.
- Coupon usage state.
- Audit/events if required.
- No invalid side effects upon rejection.

If the system does not return a rule ID, verify through observable outcomes. Do not demand that implementations expose internal structure just for testing convenience unless a test interface is explicitly designed.

## 14. Managing Evaluation Order and Multiple Simultaneous Reasons

Some business workflows:
- Stop at the first failing condition.
- Display all failing reasons.
- Execute certain actions regardless of condition outcomes.
- Perform compensating actions if a later step fails.

The decision table must express that exact semantics.

### 14.1. Example of Two Different Handling Approaches

**Approach A — First error in order**
- Invalid code → report only invalid code.
- If code valid but order below threshold → report minimum threshold.
- If both hold but customer lacks tier → report membership condition.

**Approach B — Aggregate all reasons**
- Invalid code and order below threshold → may report both if policy permits.
- Ineligible customer tier is also reported simultaneously when meaningful.

Both approaches produce the same final decision ("do not apply discount"), yet differ in UX and actions. A test checking only `discount = 0` misses message differences.

### 14.2. Independent vs. Dependent Actions

Some actions may always occur:
- Write audit event.
- Record metric.
- Log rejection reason.
- Do not create payment request.

Other actions occur only if conditions pass:
- Apply discount.
- Update coupon usage.
- Recalculate order total.

Include meaningful actions in the table to avoid checking only the final outcome while missing side effects.

## 15. Decision Tables with Access Precedence Rules

Example order-lookup rules:
- Is user logged in?
- Is user the order owner?
- Does user have an authorized support role?
- Does the order exist?

Actions:
- Allow view.
- Deny access.
- Return not found.
- Write audit event.

Clarify precedence between "order does not exist" and "user lacks permission" to avoid leaking order existence to unauthorized users. This is a security decision, never inferred from implementation.

A decision table can uncover:
- Unauthenticated user still gaining access.
- Non-owner without support role still viewing the order.
- Authorized support staff viewing without generating an audit event.
- Non-existent order leaking information via a different response.

For access control, test both positive and negative rules, responses, side effects, audits, and non-disclosure of data.

## 16. Maintaining Decision Tables When Requirements Change

Adding a new condition can double combinations if Boolean; changing actions or precedence can invalidate many existing rules.

Update workflow:
1. Record change ID and requirement source.
2. Identify added, modified, or removed conditions/actions.
3. Update value domains and constraints.
4. Regenerate the full table or reconcile affected rules.
5. Check for duplicate, missing, conflicting, and unreachable rules.
6. Update test cases, data, expected results, and traceability.
7. Run confirmation and risk-based regression.
8. Keep table versions and decision history.

Do not edit only the collapsed table. Preserving the underlying logic helps reviewers understand why rules were merged and assess impact when conditions change.

### 16.1. Detecting Duplicate or Conflicting Rules

- **Duplicate rule:** same condition combination with different actions; clarify precedence or fix the spec.
- **Conflicting action:** one rule requires both allowing and denying the same behavior.
- **Missing rule:** a valid combination has no column or no outcome.
- **Unreachable rule:** a rule cannot be reached due to constraints or an earlier rule always blocking it.
- **Ambiguous don't-care:** using "—" when the condition can actually alter the action.

## 17. Common Mistakes

| Mistake | Consequence | Better practice |
|---|---|---|
| Listing conditions without defining actions | Unclear which outcomes to verify. | Specify actions, responses, and side effects. |
| Missing implicit conditions | Table omits key combinations. | Review policies, exceptions, and defect history with business owners. |
| Using "—" for unclear data | Masks specification gaps. | Distinguish don't-care from unknown and invalid. |
| Collapsing tables without checking equivalence | Loses rules or merges distinct outcomes wrongly. | Compare actions and semantics before/after collapsing. |
| Failing to clarify precedence order | Inconsistent expected results. | Confirm first-error vs. aggregated errors. |
| Testing only successful rules | Misses rejection branches and side effects. | Cover valid, invalid, and exception rules. |
| Equating rule coverage with full combination coverage | Overstates test coverage. | State coverage type and denominator clearly. |
| Using pairwise for all risks | Misses defects requiring three or more conditions. | Expand to full/targeted combinations by risk. |
| Skipping boundary values | Misses threshold bugs. | Combine with boundary value analysis. |
| Failing to update table when policy changes | Outdated expected results. | Version the table and run impact analysis. |

## 18. Practice Exercise

### Scenario

A delivery service determines fees and deliverability based on:
- C1: Is the address inside the supported zone?
- C2: Is order weight within the limit?
- C3: Does the buyer have a free-shipping plan?
- C4: Does the order reach the minimum value to use the free-shipping plan?

Confirmed rules:
1. Unsupported zone → refuse delivery.
2. Supported zone but weight exceeds limit → refuse delivery.
3. If both hold and the customer has a free-shipping plan, waive the fee only when the order meets the minimum value.
4. Otherwise apply standard shipping fee.

**Tasks:**
1. Identify condition stubs and action stubs.
2. Build a collapsed decision table using "—" properly.
3. List rules and representative test cases.
4. Select boundary values for weight and minimum order value.
5. List actions/side effects to verify beyond displayed fee.
6. Distinguish rule coverage from full condition-combination coverage.

### Suggested Solution

**Conditions**
- C1: Supported zone?
- C2: Weight within limit?
- C3: Has free-shipping plan?
- C4: Order meets minimum value?

**Actions**
- A1: Refuse delivery.
- A2: Free shipping.
- A3: Charge standard fee.

Collapsed table by precedence order:

| Condition / Action | R1 | R2 | R3 | R4 | R5 |
|---|---|---|---|---|---|
| C1. Supported zone? | No | Yes | Yes | Yes | Yes |
| C2. Weight within limit? | — | No | Yes | Yes | Yes |
| C3. Has free-shipping plan? | — | — | No | Yes | Yes |
| C4. Order meets minimum? | — | — | — | No | Yes |
| A1. Refuse delivery | Yes | Yes | No | No | No |
| A2. Free shipping | No | No | No | No | Yes |
| A3. Charge standard fee | No | No | Yes | Yes | No |

Representative tests:
- R1: address outside supported zone.
- R2: valid address, weight over limit.
- R3: deliverable, no free-shipping plan.
- R4: has free-shipping plan, order below threshold.
- R5: has free-shipping plan, order meets threshold.

Boundary tests:
- Weight just below, exact, and just above limit.
- Order value just below, exact, and just above minimum threshold.

Beyond displayed fee, verify order total, payment amount, shipment creation, coupon/benefit usage, and audit if applicable. Executing five collapsed rules does not mean all full combinations of the four conditions ran; if full combination coverage is required, identify valid combinations and create corresponding tests.

## 19. Decision Table Template and Review Checklist

### 19.1. Blank Template

~~~text
DECISION TABLE

CONDITIONS
C1:
C2:
C3:
C4:

RULES
             R1  R2  R3  R4
C1:
C2:
C3:
C4:

ACTIONS
A1:
A2:
A3:

RULE NOTES
- Rule priority:
- Don't-care notation:
- Invalid/impossible combinations:
- Unspecified combinations:
- Source requirement / owner:
~~~

### 19.2. Checklist

**Rule analysis**
- [ ] Conditions are split clearly and have value domains?
- [ ] Compound conditions are split where needed?
- [ ] Thresholds, timing, and state boundaries are identified?
- [ ] Important actions and side effects are listed?
- [ ] Precedence order and error aggregation are confirmed?

**Table construction**
- [ ] Valid combinations are covered according to objectives?
- [ ] Missing, duplicate, conflicting, or impossible rules are reviewed?
- [ ] "—" is used only when the condition truly does not affect the outcome?
- [ ] Collapsing preserves semantics and actions?
- [ ] Requirement source and approver are recorded?

**Test design**
- [ ] Each important rule has test cases and representative data?
- [ ] Expected results have clear oracles?
- [ ] Side effects and final states are verified?
- [ ] Boundary values are combined appropriately?
- [ ] Coverage is named accurately with its denominator?

**Maintenance**
- [ ] Tables and test cases have version/change history?
- [ ] Impact analysis runs when requirements change?
- [ ] New rules trace to tests and related defects?
- [ ] Untested risks and combinations are reported?

## 20. Takeaway

**Decision tables turn multi-condition business rules into reviewable, testable rules.** Begin by identifying conditions, value domains, actions, and precedence order. Build the full table to see combinations; collapse only when you can prove omitted conditions genuinely do not alter outcomes.

Every important rule should become a test case with concrete data, initial state, expected result, and oracle. Distinguish rule coverage from full condition-combination coverage, combine with boundary value analysis, and prioritize by risk. When rules change, update the table, test cases, and traceability together.

Before finalizing a table, ask: **"Does every valid combination have an explicit decision, do actions follow the right order and side effects, and what kind of coverage does the test suite actually prove?"**
