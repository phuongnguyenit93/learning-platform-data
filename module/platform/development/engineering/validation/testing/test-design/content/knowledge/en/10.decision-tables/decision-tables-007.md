# Rule Coverage and the Limits of Testing Only Typical Flows

## Objective

A feature often has multiple input conditions, and each combination of conditions can lead to a different outcome. By testing only the typical flow—such as when the user has sufficient permissions, valid data, and all dependencies working normally—a team may confirm one successful journey yet miss rejection rules, exceptions, and interactions between conditions.

Decision Table Testing helps systematically list conditions, condition combinations, and corresponding actions. As a result, the team can see which rules are already tested, which rules lack test cases, and which combinations need confirmation as impossible. This technique is particularly useful for business logic with multiple `AND`, `OR` conditions, precedence order, or outcomes that vary by cause.

Within `VALIDATION_TESTING_TEST_DESIGN`, decision tables help convert business rules into test cases with clear inputs, expected results, and traceability. This lesson focuses on building tables that cover rules, assessing gaps when choosing only common flows, reducing tables with justification, and understanding the technique's limits.

## 1. Why is testing only the typical flow insufficient?

The typical flow (happy path) usually describes the case where all conditions are favorable: the user has permission, data is valid, resources are sufficient, auxiliary services respond, and the operation is accepted. This flow must be tested, yet it proves only a fraction of behavior.

A feature may also have to handle:

- One failing condition, such as a customer not belonging to an eligible discount group.
- Multiple conditions failing simultaneously, such as an expired code and an order below threshold.
- Data or state changing between validation time and confirmation time.
- Priority rules when multiple rejection causes appear together.
- Exceptions, boundary values, or uncommon states with severe consequences.
- Invalid or impossible input combinations under the business model.

If only the success flow is tested, defects such as skipped permission checks, miscalculated thresholds, misapplied discounts, or data modification upon rejection may go undetected.

### 1.1. Example of typical-flow gaps

Suppose a discount code applies only when the customer is a member, merchandise value meets the threshold, and the code is still valid. One test case with all three conditions true proves the acceptance branch works. It does not prove the system rejects properly when each individual condition is false, or how it behaves when two or three conditions are simultaneously false.

| Membership condition | Meets threshold | Code valid | Expected behavior |
|---|---|---|---|
| Yes | Yes | Yes | Accept code |
| Yes | Yes | No | Reject because code expired |
| Yes | No | Yes | Reject because threshold not met |
| No | Yes | Yes | Reject because customer is ineligible |

The four rows above show the success flow and three cases where only one condition fails. However, combinations with two or three failing conditions remain. If messages, precedence order, or data effects depend on those combinations, the team must examine them before concluding coverage is sufficient.

### 1.2. Typical flow and rule coverage are two different concepts

A test case can walk through many steps and produce abundant evidence yet still test only one decision rule. Conversely, a small decision table can reveal many unrepresented rules even when the current test suite contains many UI scenarios.

Therefore, when evaluating a test suite, ask:

- Does every rule in the table have at least one test case?
- Has each condition been tested at all important values?
- Have all distinct outcomes and business effects been verified?
- Have multi-failure combinations or high-risk interactions been considered?
- Do untested combinations have clear reasons and accepted residual risk?

## 2. Structure of a decision table

A decision table represents relationships between conditions and actions. Each rule column describes one combination of condition values; the action section tells what the system must do when that combination occurs.

Main components:

- **Condition:** a question or factor that changes the decision, typically taking Yes/No, True/False, or a set of values.
- **Action:** an outcome or effect the system must perform.
- **Rule:** a column describing a condition combination and corresponding actions.
- **Don't care value:** a symbol indicating that the condition can take any value without altering the actions of the reduced rule.
- **Rule ID:** an identifier used to trace to test cases and source requirements.

### 2.1. Condition rows and action rows

A simple template:

| Component | R1 | R2 | R3 |
|---|---|---|---|
| Condition A | Yes | Yes | No |
| Condition B | Yes | No | No |
| Action 1 | Yes | No | No |
| Action 2 | No | Yes | Yes |

In this table, R1, R2, and R3 are three distinct rules. When converted into test cases, each rule needs concrete data, preconditions, triggering action, and expected result.

### 2.2. Using Yes/No, True/False, and other values

For binary conditions, use `Y/N` or `Yes/No` to avoid ambiguous interpretation. For multi-value conditions, explicitly list meaningful values, such as account statuses `ACTIVE`, `LOCKED`, `PENDING`.

Do not force a multi-state condition into Yes/No if merging loses behavioral differences. If `LOCKED` and `DELETED` have different responses or effects, they should be separate condition values or separate conditions.

### 2.3. Meaning of the "don't care" mark

The `-` symbol means the condition value does not affect the action of the rule being represented. It does not mean the team has tested every value of that condition.

For example, if all requests from a locked account are rejected with the exact same outcome regardless of whether the discount code is still valid, one rule can be written with `Account active = No` and other conditions as `-`. This reduced rule represents multiple concrete combinations, yet does not itself prove those combinations were executed individually.

Use `-` only when actions and observable outcomes truly remain unchanged. If the system must display different rejection reasons, write different logs, or produce different effects depending on conditions, that condition cannot be omitted.

## 3. Building a table from business rules

### Step 1: Identify the decision to test

Clearly state the decision the system must make, such as accepting a promo code, allowing login, approving a request, or calculating a fee. Do not start with a list of screens or UI operations.

### Step 2: Gather conditions affecting the decision

Read specifications, acceptance criteria, business rules, and relevant contracts. List conditions that can alter actions or outcomes.

Example with promo codes:

- Does the customer belong to the permitted group?
- Does the eligible merchandise value reach the threshold?
- Is the code valid at application time?

Every condition must have an evaluable definition. "Suitable customer" must be translated into a confirmed role, membership tier, or specific criterion.

### Step 3: Define condition values

For each condition, determine possible values and how to classify them. Binary conditions have two values. Multi-state conditions may require multiple values or splitting into independent conditions.

### Step 4: List combinations and outcomes

Create rule columns for feasible combinations. With `n` independent binary conditions, there are at most `2^n` combinations. Never omit a combination just because it is rare; first determine whether it is impossible, produces no distinct outcome, or is low-risk and excluded by a justified decision.

### Step 5: Define actions and priority order

For each combination, record required actions, states, messages, or effects. If multiple conditions fail together and the system displays only one reason, there must be an approved priority rule. Do not guess which condition is checked first.

### Step 6: Review completeness and consistency

Check all combinations to spot duplicate columns, missing columns, conflicting actions, and meaningless conditions. Ask the business owner to confirm unclear or impossible cases.

### Step 7: Convert rules into test cases

Each selected rule needs test cases linked to the rule ID, conditions, data, actions, and expected result. A test case may use one or multiple assertions if they verify the same business decision together.

## 4. Complete example: discount code application decision

Suppose the approved business rules are as follows:

1. Only customers in the permitted membership group may use the code.
2. Eligible merchandise value must reach at least 300,000 VND.
3. The code must be valid at the time of application.
4. If all three conditions are met, the code is accepted with a 10% discount on eligible merchandise value.
5. If multiple conditions fail simultaneously, the system displays one reason in priority order: membership status, value threshold, then code validity.
6. When the code is rejected, shipping fee, merchandise value, and current promotion status of the order remain unchanged.

This is an illustrative example to demonstrate the method. In an actual project, thresholds, discount rates, membership conditions, and priority order must come from approved sources.

### 4.1. Defining conditions

| ID | Condition | Yes (Y) | No (N) |
|---|---|---|---|
| C1 | Customer meets membership eligibility? | In permitted group | Not in permitted group |
| C2 | Merchandise value meets threshold? | 300,000 VND or more | Under 300,000 VND |
| C3 | Code still valid? | Valid at application time | Expired or not yet effective |

With three binary conditions, the full table has `2^3 = 8` combinations.

### 4.2. Full decision table

| Condition / Action | R1 | R2 | R3 | R4 | R5 | R6 | R7 | R8 |
|---|---|---|---|---|---|---|---|---|
| C1: Meets membership eligibility? | Y | Y | Y | Y | N | N | N | N |
| C2: Meets threshold? | Y | Y | N | N | Y | Y | N | N |
| C3: Code still valid? | Y | N | Y | N | Y | N | Y | N |
| **A1: Accept code, 10% discount** | Y | N | N | N | N | N | N | N |
| **A2: Reject due to membership status** | N | N | N | N | Y | Y | Y | Y |
| **A3: Reject due to threshold not met** | N | N | Y | Y | N | N | N | N |
| **A4: Reject due to invalid code** | N | Y | N | N | N | N | N | N |

Each column expresses a rule with a deterministic outcome. The stated priority order explains why R4 (customer eligible, below threshold, and invalid code) is rejected for threshold; R6, R7, and R8 are rejected for membership status.

### 4.3. Linking rules to test cases

| Test case | Rule | Representative data | Expected result |
|---|---|---|---|
| TC-PROMO-01 | R1 | Member; items 350,000 VND; valid code | Accept code; discount 35,000 VND per 10% formula |
| TC-PROMO-02 | R2 | Member; items 350,000 VND; expired code | Reject due to invalid code; order data unchanged |
| TC-PROMO-03 | R3 | Member; items 250,000 VND; valid code | Reject due to threshold not met; order data unchanged |
| TC-PROMO-04 | R4 | Member; items 250,000 VND; expired code | Reject due to threshold not met per priority order; order data unchanged |
| TC-PROMO-05 | R5 | Non-member; items 350,000 VND; valid code | Reject due to membership status; order data unchanged |
| TC-PROMO-06 | R6 | Non-member; items 350,000 VND; expired code | Reject due to membership status per priority order |
| TC-PROMO-07 | R7 | Non-member; items 250,000 VND; valid code | Reject due to membership status per priority order |
| TC-PROMO-08 | R8 | Non-member; items 250,000 VND; expired code | Reject due to membership status per priority order |

In this example, each test case verifies one column of the full table. A shared fixture or baseline data can be used to create accounts and orders, provided the initial state matches each rule's conditions.

### 4.4. A detailed test case

**TC-PROMO-04 — Prioritize threshold rejection when code is also expired**

- **Linkage:** Rule R4; clauses on threshold and priority order.
- **Preconditions:** Customer belongs to membership group; order has no code applied; eligible merchandise value is 250,000 VND; code has expired; current shipping fee is 25,000 VND.
- **Action:** Customer applies the discount code.
- **Expected result:** Code is rejected; displayed reason is threshold not met per confirmed priority order.
- **Additional assertions:** Applied code state unchanged; merchandise value remains 250,000 VND; shipping fee remains 25,000 VND; no discount transaction created.
- **Evidence:** Response code, rejection reason text, order state before/after, and related transaction record if any.

This test case checks a combination with multiple failing conditions. If the team only has TC-PROMO-01, priority bugs between threshold and code validity will go undetected.

## 5. Evaluating decision table coverage

Do not rely on a single coverage number to assert test suite quality. Distinguish coverage levels because each answers a different question.

### 5.1. Rule coverage

Rule coverage measures the proportion of rules executed at least once.

\[
\text{Rule coverage} = \frac{\text{Number of tested rules}}{\text{Total number of feasible rules}} \times 100\%
\]

In the 8-rule table, running only R1 yields rule coverage of `1/8 = 12.5%`. Running R1, R2, R3, and R5 yields rule coverage of `4/8 = 50%`. The second test suite checks one success flow and each individual rejection cause, yet still leaves multi-failure combinations R4, R6, R7, and R8 untested.

### 5.2. Condition coverage

Condition coverage checks whether each condition has taken all required values. For binary conditions, this usually requires at least one Y and one N for each condition.

The test suite R1, R2, R3, and R5 shows:

- C1 takes both Y and N.
- C2 takes both Y and N.
- C3 takes both Y and N.

Thus, the test suite has 100% condition coverage under this simple definition, while rule coverage is only 50%. That proves testing each condition value does not mean testing every combination. When rules involve interactions or precedence order, examine rule coverage and high-risk combinations.

### 5.3. Action and outcome coverage

Action coverage examines executed actions, such as accept, reject, and preserve data. Outcome coverage examines distinct business outcomes, such as rejecting due to lack of permission, due to not meeting threshold, or due to expiration.

Several rules may lead to the same high-level action yet differ in detailed outcome. For example, R2 and R3 both reject the code, yet for different reasons. If the reason is part of the requirement, testing only the "reject" action is insufficient.

### 5.4. Do not equate table coverage with code coverage

Rule coverage is a metric based on business rules in the table. It is not automatically equivalent to statement, branch, condition, or path coverage of source code. One rule may invoke multiple technical branches; multiple rules may share one branch. Use additional testing evidence aligned with technical goals when necessary.

## 6. Limits when selecting only typical rules

### 6.1. Missing combinations with multiple failing conditions

A test suite may check success and each individual rejection reason while still missing cases where two or more conditions fail simultaneously. Those combinations can expose defects in priority order, messaging, audit logging, or data state.

### 6.2. Missing condition interaction defects

A condition may work in isolation yet lead to the wrong branch when combined with another condition. For example, a promo code is valid only for a customer group in a specific region. If testing covers only members in the supported region and guest users in another region, the team may miss defects when those two factors are combined inversely.

### 6.3. Ignoring priority order

When multiple conditions fail, the system may have to pick one reason, one error code, or one handling step. If tests check only individual conditions, priority bugs will not surface. Priority order must be described in rules and tested using combinations with multiple failing conditions.

### 6.4. Ignoring state and timing

Decision tables usually describe a specific point in time or state. If a condition changes while a transaction is being processed—such as inventory dropping after the validation step—a static table may miss race-condition bugs. Combine state transition, concurrency, or timing tests when business logic depends on these factors.

### 6.5. Ignoring boundary data and input domains

A condition like "meets threshold" may be represented as Y/N, yet the table does not itself verify whether 299,999, 300,000, or 300,001 VND is classified properly. Combine equivalence partitioning and boundary value testing to verify calculations and comparison operators.

### 6.6. Ignoring dependency errors and non-functional requirements

Business decision tables do not automatically cover timeouts, connection drops, load limits, transport security, resilience, or performance. If these conditions affect the decision, model them in an appropriate table or design dedicated tests.

### 6.7. The initial rule set may be incomplete

A table covers only conditions the team has identified. If requirements omit a condition—such as a code usage-count limit or paid order status—even a 100%-tested table may fail to reflect full business rules. Review requirement sources and consult the business owner.

## 7. Reducing table size without losing critical rules

With `n` independent binary conditions, theoretical combinations grow as `2^n`. Six conditions yield 64 combinations; ten conditions yield 1,024 combinations. It is not always necessary to write a separate test column for every combination, yet every reduction decision must be justified.

### 7.1. Merging rules with identical actions

If multiple combinations lead to the exact same action with no differences in messages, states, side effects, or evidence to verify, they can be merged using `-`.

For example, if any ineligible customer is rejected with the identical response and no separate reason, the remaining combinations can be merged into one rule: C1 = N, C2 = -, C3 = -.

However, a merged rule does not prove every individual combination was executed. If conditions or interactions must be verified, additional test cases for those values still need to be chosen.

### 7.2. Excluding impossible combinations

Some combinations cannot occur under the data model or workflow, such as `PAID` and `UNPAID` simultaneously if status is a single-valued enum. Document the exclusion reason and basis from the model or rules.

Never exclude a combination just because it is rare or hard to prepare data for. If it can occur in practice or through integration defects, treat it as a test case.

### 7.3. Using decomposed tables or subtables

For large business logic, split tables by decision or condition group, for example:

- User eligibility verification table.
- Order eligibility table.
- Discount calculation table.
- Payment impact table.

Between tables, explicitly specify which output of an earlier table becomes an input condition of a later table. Test integration to ensure combined results work correctly.

### 7.4. Using controlled pairwise testing

Pairwise testing selects a test set such that every pair of values across parameters appears at least once. It can reduce combinations when many parameters interact independently at the pairwise level.

Pairwise does not guarantee covering all combinations of three or more conditions, does not guarantee covering every rule in a table, and does not replace explicitly required combinations. If a priority rule depends on three conditions failing simultaneously, test that exact combination even when pairwise has covered every pair.

### 7.5. Risk-based prioritization

When resources are limited, prioritize combinations with high likelihood and impact:

- Conditions involving access rights, money, data, or transactions.
- Rules with priority order or multiple branches.
- Combinations with defect history or recent changes.
- Cases capable of creating irreversible states.
- Dependency error or retry branches that can cause duplicate effects.

Prioritization must be accompanied by documenting untested portions and residual risk. Do not report 100% rule coverage if some feasible rules were skipped.

## 8. Cases requiring combination with other techniques

Decision Table Testing is one test design technique, not a replacement for all other techniques.

| Rule characteristic | Suitable complementary technique | Reason |
|---|---|---|
| Numeric thresholds or value intervals | Equivalence partitioning, boundary values | Select representatives and check transition points |
| Depends on prior state and event | State Transition Testing | Test valid, invalid transitions and final states |
| Many independent parameters, large combinations | Pairwise or controlled combinatorics | Reduce combination count with justification |
| High risk or severe consequences | Risk-based testing | Prioritize branches with major impact |
| Concurrent or asynchronous processing | Concurrency, integration, and eventual consistency testing | Verify contention, ordering, and convergence |
| Speed, load, or recovery requirements | Performance, resilience, or recovery testing | Verify non-functional attributes |

For example, a decision table may state that an order is confirmed when inventory is sufficient. Boundary value testing checks quantity exactly equal to stock; concurrency testing verifies two requests competing for the last unit; state testing verifies the order transitions from `PENDING` to `CONFIRMED` properly.

## 9. Converting decision tables into traceable test suites

Every test case should link bidirectionally to rules. A useful information template includes:

| Field | Content |
|---|---|
| Test Case ID | Unique test case identifier |
| Decision Table ID | Source decision table identifier |
| Rule ID | Tested rule column identifier |
| Requirement / Rule source | Approved requirement or rule identifier |
| Conditions | Specific condition values in the test |
| Preconditions | Initial state and data |
| Action | Business action triggering the decision |
| Expected result | Expected action, state, message, and effects |
| Assertions | Specific verification conditions |
| Evidence | Valid response, data, event, or log |
| Status | PASS, FAIL, BLOCKED, or project-defined status |

### 9.1. From rule columns to test data

For each column, turn condition values into concrete data. For example, C2 = Y requires picking a value clearly inside the threshold-met partition when testing the rule, then adding values right at the threshold in a separate BVA set. C3 = N requires specifying whether the code is expired or not yet effective if those two scenarios behave differently.

Do not leave conditions in the table as merely "true" or "false" without knowing how to prepare data to achieve that condition.

### 9.2. One rule may need multiple test cases

A rule column may need multiple representative data points if an input partition is wide, has boundary values, has technical variants, or carries high risk. For example, R1 accepting a promo code might need one test at a mid-domain order value and additional tests at the threshold, in another currency, or in another locale if supported.

100% rule coverage does not mean every value in each partition has been tested. Clearly report rule coverage alongside complementary techniques.

### 9.3. Do not merge test cases just to reduce count

Multiple assertions can be checked in one test case if they verify one decision together. However, rules with independent preconditions, actions, or outcomes should be separated for accurate reporting. If one test case executes multiple rules sequentially, a failure in the first rule may prevent later rules from executing.

## 10. Analyzing a test suite that selects only typical flows

Returning to the eight-rule promo code table, suppose the current test suite has only:

- TC-PROMO-01: R1, all conditions met.
- TC-PROMO-02: R2, only code expired.
- TC-PROMO-03: R3, only value below threshold.
- TC-PROMO-05: R5, only customer ineligible.

This test suite tested every Y/N value of each condition yet covered only 4/8 rules, or 50% rule coverage. The remaining four combinations have multiple conditions failing simultaneously and remain unverified. In this example, R4, R6, R7, and R8 are especially important because they test rejection-reason priority order.

A justified assessment should record:

| Gap | Risk | Recommended action |
|---|---|---|
| R4 untested | System may pick the wrong reason between threshold and code validity | Add test with both conditions failing |
| R6–R8 untested | Priority order may fail when membership fails along with other conditions | Add at least representative combinations per priority requirements |
| Value right at threshold untested | Wrong operator `>` might be used instead of `>=` | Add BVA at 299,999, 300,000, and 300,001 VND |
| Code not yet effective untested | May be handled differently from expired code | Confirm rule and add separate partition if behavior differs |

If R6–R8 are all proven to have the identical observable outcome and there is no requirement to check each combination, merging them with `-` can be considered. However, if the objective is to verify priority order, combinations that distinguish that order are still needed.

## 11. Common mistakes when using decision tables

| Mistake | Consequence | Remedy |
|---|---|---|
| Creating columns only for success flows | Misses rejection and exception branches | List condition combinations and actions before selecting tests |
| Testing only individual failing conditions | Misses bugs when multiple conditions fail together | Add risky combinations and priority rules |
| Using `-` arbitrarily | Wrongly merges differing outcomes | Use only when actions and observable outcomes truly do not change |
| Not documenting priority order | Indeterminate expected result when multiple conditions fail | Confirm priority rules with business owner |
| Merging states with differing behavior | Misses handling branches | Split states or conditions by outcome |
| Excluding combinations for being rare | Overlooks defects with severe consequences | Base decisions on likelihood, impact, and infeasibility evidence |
| Confusing condition coverage with rule coverage | Overestimates coverage | Report each coverage type separately |
| Using pairwise instead of mandatory rules | Misses multi-condition interactions | Add tests for identified rules and combinations |
| Ignoring boundary values | Fails to verify condition classification | Combine EP and BVA |
| Not tracing columns to test cases | Hard to tell which rules are missing | Tag Decision Table ID and Rule ID on test cases |

## 12. Checklist before finalizing a decision table

- [ ] Business decision and test scope are clearly defined.
- [ ] All conditions changing outcomes are listed.
- [ ] Values of each condition are clearly defined and unambiguous.
- [ ] Feasible combinations have been examined; excluded combinations have reasons.
- [ ] Every rule has specific actions and expected results.
- [ ] Priority rules when multiple conditions fail simultaneously are confirmed.
- [ ] The `-` symbol is used only when the condition truly does not affect the outcome.
- [ ] Success flows, rejections, exceptions, and high-risk combinations are considered.
- [ ] Rule coverage, condition coverage, and outcome coverage are distinguished.
- [ ] Boundary values, states, concurrency, and dependency errors are tested with appropriate techniques.
- [ ] Every test case traces to the table, rule, and requirement source.
- [ ] Test gaps and residual risks are documented.

Decision tables help teams see relationships between conditions and actions rather than relying solely on common journeys. A quality test suite needs to cover feasible rules and meaningful interactions while explicitly stating the limits of untested combinations. By combining tables with equivalence partitioning, boundary values, state testing, and risk-based prioritization, teams can justify why their test scope aligns with product requirements and risks.