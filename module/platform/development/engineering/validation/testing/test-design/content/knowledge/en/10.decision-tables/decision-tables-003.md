# Building the Full Table Before Simplifying

## Learning objectives

After this lesson, you will be able to convert multi-condition business rules into a full decision table; list all possible condition combinations; determine the actions or outcomes for each rule; detect invalid combinations, gaps, and conflicts; and simplify the table while preserving confirmed behavior. You will also be able to convert each rule into test cases with data, expected results, and traceability links.

## 1. What is a decision table?

A **Decision Table** is a technique for representing business rules using conditions, condition values, and corresponding actions or outcomes. Each rule column describes one combination of conditions; the action section specifies what the system must do when that combination occurs.

This technique is suitable when the outcome depends on multiple conditions at the same time. For example, accepting a discount code may depend on membership status, code validity, order value, and whether the order already has another promotion. Testing each condition in isolation is not enough to prove the system handles them properly when combined.

A decision table helps the team answer these questions:

- Which conditions affect the decision?
- What values or states does each condition have?
- Which combinations can occur?
- Which action or outcome does each combination lead to?
- Are there any unspecified, conflicting, or impossible combinations?
- Which rules can be merged after behavior has been fully determined?

**Building the full table before simplifying** is an essential principle. The full table makes every combination within the modeling scope visible. Only after each combination has been evaluated and has clear actions should the team consider merging rules that share the same behavior. Simplifying too early risks letting an omitted condition obscure an unexamined case or a business difference.

## 2. When should a decision table be used?

Use a decision table when:

- The outcome depends on two or more conditions.
- Conditions can combine in multiple ways.
- Rules have multiple branches for acceptance, rejection, or exception handling.
- There are precedence rules when multiple conditions are simultaneously true or false.
- The team needs to prove relevant combinations have been considered.
- Stakeholders have differing interpretations of behavior in specific combinations.

Common examples:

- Checking access rights by role, account status, and resource type.
- Calculating fees or discounts by zone, order value, and shipping method.
- Approving transactions by limit, customer type, and risk level.
- Allowing refunds by order status, time limit, and payment method.
- Handling login by account status, password, and additional authentication factor.

A decision table is not the best choice for every problem. If behavior depends primarily on event order and prior state, state transition testing may be more appropriate. If there is only a single interval-based condition, equivalence partitioning and boundary value analysis may be simpler. For rules with multiple interacting conditions, decision tables clarify the combined logic.

## 3. Structure of a decision table

A decision table usually has four parts:

1. **Conditions:** factors affecting the decision.
2. **Condition entries:** the value or state of each condition in a rule.
3. **Rules:** each column describes a combination of condition values.
4. **Actions:** the behavior or outcome to apply for that rule.

Structural example:

| Component | R1 | R2 | R3 |
|---|---|---|---|
| Condition 1 | Yes | Yes | No |
| Condition 2 | Yes | No | Yes |
| Action A | Execute | No | No |
| Action B | No | Execute | Execute |

Condition names must be questions whose values can be determined. "Is account valid?" is clearer than "Account". Actions must also describe what the system performs, such as "Allow creating transaction", "Reject because account is locked", or "Charge 25,000 VND fee".

### 3.1. Conditions

Conditions are usually written as questions or attributes affecting the decision:

- Is the account active?
- Is the code still valid?
- Does the order value reach the threshold?
- Does the requester have the right role?
- Does the transaction exceed the limit?

Include in the table only conditions that can change an action within the scope being analyzed. If an attribute does not affect the outcome, there is no need to add it just to make the table look fuller.

### 3.2. Condition entries

For binary conditions, you can use:

- **Y (Yes):** the condition is true.
- **N (No):** the condition is false.

For multi-state conditions, directly write the confirmed values, such as ACTIVE, LOCKED, CLOSED. For numeric conditions, domains such as "less than 500,000" and "500,000 and above" can be used once boundaries are defined.

The **–** symbol usually denotes "does not matter for this rule" (don't care): the action remains the same regardless of which value that condition takes within its modeled domain. This symbol is used only when the team has proven the condition genuinely does not change the rule's action. It does not mean the value is unknown, data is not applicable, or analysis has not been done.

### 3.3. Rules

Each rule column is a combination of condition values. With \(n\) independent binary conditions, the theoretical number of combinations is:

\[
2^n
\]

With conditions having \(v_1, v_2, \ldots, v_n\) values respectively, the theoretical number of combinations is:

\[
\prod_{i=1}^{n} v_i
\]

This is the number of combinations before excluding impossible cases due to business constraints. For example, a transaction cannot be both "not yet created" and "paid" at the same time. The team must explicitly record impossible combinations and their reasons, not silently omit them from the table.

### 3.4. Actions

The action section describes what the system must do or the expected outcomes. You can use:

- **X:** the action is executed.
- Blank cell or **–:** the action is not executed, if the table convention defines this clearly.
- Specific value: fee amount, status, result code, or message type.

Distinguish "do not execute action" from "action unknown". A blank cell only has meaning when the convention explicitly states it. If requirements have not defined the behavior, mark it as an open question or needing clarification; do not leave it blank and treat it as finished.

## 4. Process for building the full table

### Step 1: Identify one decision to model

Choose one business behavior or decision with a clear scope. For example: "Does the system accept applying a discount code to the current order?"

A table should focus on one decision or one group of related actions. Attempting to put the entire checkout, shipping, refund, and account management flows into one table will cause conditions to grow rapidly and make the table difficult to review.

### Step 2: Extract conditions from requirements

Read confirmed requirements, rules, and examples to find conditions that affect the decision. Write each condition so readers can determine its value consistently.

Example:

- Is the member account active?
- Is the discount code still valid?
- Does the post-discount merchandise value meet the minimum threshold?
- Does the order already have another promotion?

Avoid combining two independent questions into one condition like "Are member and code both valid?". If combined, the team has difficulty knowing which combination causes which behavior and may miss separate handling for each condition.

### Step 3: Define value domains for each condition

For each condition, list its possible values and applicable scope.

Example:

| Condition | Values in model |
|---|---|
| Is member account active? | Y / N |
| Is discount code still valid? | Y / N |
| Does merchandise value meet threshold? | Y / N |
| Does order already have another promotion? | Y / N |

If a condition is not genuinely binary, do not force it into Y/N. For example, account status may include ACTIVE, LOCKED, PENDING, and CLOSED; grouping statuses into Y/N is only appropriate when every status in the same group shares the exact behavior under test.

### Step 4: List all combinations

With four binary conditions, there are \(2^4 = 16\) theoretical combinations. With three binary conditions, there are \(2^3 = 8\) combinations.

They can be listed using binary ordering, a spreadsheet, or a combination generator. What matters is not skipping a combination just because it seems rare or hard to prepare data for. Evaluate each combination after listing them all.

### Step 5: Evaluate feasibility of each combination

For each column, determine whether that combination can occur in the system.

- If it can occur, keep it to determine actions.
- If it cannot occur, clearly record the constraint making that combination infeasible.
- If information is insufficient, mark it as needing confirmation.
- If it can occur only after a sequence of events, record the required preconditions or state.

Do not mark a combination as "impossible" merely because the team does not yet know how to create the data. Data preparation difficulty and business feasibility are two different issues.

### Step 6: Fill in actions for each rule

Use confirmed requirements or decisions to determine the actions corresponding to each combination. Consider:

- Does the system accept or reject?
- Are multiple actions executed together?
- Does any action exclude another action?
- If multiple conditions are unsatisfied, does the system return one prioritized reason or all reasons?
- Are there data changes, fee calculations, log entries, or messages emitted?
- If no action is described, is there a default rule?

If actions cannot be filled in because requirements are still ambiguous, record a clarification question. Do not pick an action yourself to fill a blank cell.

### Step 7: Review completeness and consistency

Before simplifying, check:

- Every possible combination has a confirmed action or outcome.
- No column contains conflicting condition values.
- No two rules apply to the same combination with different actions, unless a defined precedence rule exists.
- No valid combination has been forgotten.
- Actions do not conflict with source rules.
- Default rules or remaining cases are clearly represented.
- Assumptions and open questions are separated from confirmed content.

### Step 8: Simplify after the full table is confirmed

Begin merging rules only once every combination has been examined. Merging must preserve actions and business meaning. The next section explains how to do this.

## 5. End-to-end example: discount code application decision

Suppose the business owner has confirmed the following illustrative rules:

1. Only active members may apply the code.
2. The code must still be valid.
3. The post-discount merchandise value at the item level must be 500,000 currency units or higher.
4. The code cannot be combined with another promotion.
5. When multiple conditions fail, the system displays only one rejection reason in priority order: inactive account first, then invalid/expired code, and finally order below threshold or already having another promotion.
6. If all conditions are met, the system applies the code and calculates the discount per program rules.

These are hypothetical rules confirmed for this learning example, not default behavior for every system. In particular, message priority order must be confirmed by the business owner in a real system.

To focus on building the table, first examine three conditions:

- **C1:** Is the member active?
- **C2:** Is the code still valid?
- **C3:** Does merchandise value meet the minimum threshold?

In this illustration, the table is restricted to orders that do not yet have another promotion; this is a fixed precondition, not a condition variable in the three-dimensional table. The case where an order already has a promotion falls outside this table's scope and must be modeled with an additional rule or table if testing is needed. Therefore, the eight columns below fully cover the three listed conditions within the stated precondition scope.

### 5.1. Listing all combinations before filling actions

Three binary conditions produce eight combinations:

| Rule | C1: Member active? | C2: Code valid? | C3: Meets threshold? |
|---|---|---|---|
| R1 | Y | Y | Y |
| R2 | Y | Y | N |
| R3 | Y | N | Y |
| R4 | Y | N | N |
| R5 | N | Y | Y |
| R6 | N | Y | N |
| R7 | N | N | Y |
| R8 | N | N | N |

At this step, no columns are merged yet. Each combination is kept separate so the team can evaluate behavior, even if some columns later share the same outcome.

### 5.2. Filling actions for each combination

According to the priority order confirmed in the example:

- If C1 = N, reject because member account is inactive, regardless of C2 and C3.
- If C1 = Y and C2 = N, reject because code is invalid or expired, regardless of C3.
- If C1 = Y, C2 = Y, and C3 = N, reject because order has not met threshold.
- Only when C1 = Y, C2 = Y, and C3 = Y is the code applied.

Full decision table:

| Condition / Action | R1 | R2 | R3 | R4 | R5 | R6 | R7 | R8 |
|---|---|---|---|---|---|---|---|---|
| **C1. Is member active?** | Y | Y | Y | Y | N | N | N | N |
| **C2. Is code still valid?** | Y | Y | N | N | Y | Y | N | N |
| **C3. Does merchandise value meet threshold?** | Y | N | Y | N | Y | N | Y | N |
| **A1. Apply discount code** | X |  |  |  |  |  |  |  |
| **A2. Reject: account inactive** |  |  |  |  | X | X | X | X |
| **A3. Reject: code invalid/expired** |  |  | X | X |  |  |  |  |
| **A4. Reject: threshold not met** |  | X |  |  |  |  |  |  |
| **A5. Calculate discount per program** | X |  |  |  |  |  |  |  |

In this table, a blank cell in the action section means that action is not executed according to the table's convention. It does not mean no decision has been made. If the system must display multiple reasons simultaneously, the action structure would be different and would require separate confirmation.

The table clearly shows:

- R1 is the only case where the code is applied.
- R2 is rejected because merchandise value has not met the threshold.
- R3 and R4 are rejected because the code is no longer valid; the threshold condition does not change the prioritized reason.
- R5 through R8 are all rejected because the account is inactive; the remaining two conditions do not change the outcome in this rule.

### 5.3. Checking table completeness

Before simplifying, review each column:

| Rule | Review question | Outcome per example |
|---|---|---|
| R1 | When all conditions are met, is there an action to apply the code? | Yes: apply and calculate discount. |
| R2 | What if code is valid and account is eligible, but order has not met threshold? | Reject due to threshold not met. |
| R3 | What if code is expired when other conditions are met? | Reject due to invalid/expired code. |
| R4 | When both code and threshold fail, which reason takes priority? | Reject due to invalid/expired code per confirmed order. |
| R5–R8 | When account is inactive, do remaining conditions change the outcome? | No: always reject due to inactive account. |

If the business owner has not confirmed priority order between reasons, R4 cannot yet have an official expected result. In that case, record an open question rather than picking a reason yourself.

## 6. Simplifying the table without losing rules

Simplifying a decision table means merging rule columns that share the same actions when one or more conditions do not affect the outcome. The purpose is to make the table easier to read and reduce repetition while preserving confirmed behavior.

Simplify only after the full table has been reviewed. Do not use "–" to hide an unexamined condition.

### 6.1. Finding rules with identical actions

Compare the columns:

- R3 and R4 have the same action: reject due to invalid/expired code. The two columns differ only in C3.
- R5, R6, R7, and R8 have the same action: reject due to inactive account. These columns differ in C2 and C3.

Because the outcome does not change across those differing conditions, the columns can be merged per the confirmed precedence rule.

### 6.2. Replacing non-impacting conditions with "–"

Table after simplification:

| Condition / Action | M1 | M2 | M3 | M4 |
|---|---|---|---|---|
| **C1. Is member active?** | Y | Y | Y | N |
| **C2. Is code still valid?** | Y | Y | N | – |
| **C3. Does merchandise value meet threshold?** | Y | N | – | – |
| **A1. Apply discount code** | X |  |  |  |
| **A2. Reject: account inactive** |  |  |  | X |
| **A3. Reject: code invalid/expired** |  |  | X |  |
| **A4. Reject: threshold not met** |  | X |  |  |
| **A5. Calculate discount per program** | X |  |  |  |

Interpretation:

- **M1:** Member active, code valid, and order meets threshold → apply code.
- **M2:** Member active, code valid, but order below threshold → reject due to threshold not met.
- **M3:** Member active, but code no longer valid → reject due to invalid/expired code, regardless of order value.
- **M4:** Member inactive → reject due to inactive account, regardless of code and order value.

Every "–" in the simplified table has a reason: that condition varied across the full columns while the action remained unchanged. This symbol must never be used for an unknown condition or an unevaluated combination.

### 6.3. Conditions for merging rules

Merge only when all of the following conditions are satisfied:

1. The columns have the exact same set of actions and the same business outcome.
2. Differences between columns lie only in conditions that do not alter actions.
3. There are no differing side effects such as logging, sending notifications, updating data, or emitting events.
4. There are no differences in error codes, messages, permissions, deadlines, or evidence to preserve.
5. The omitted conditions are genuinely unimportant within the rule scope being modeled.
6. Merging does not obscure a distinct requirement or risk that needs testing.

If two rules both reject but return different error codes, they do not have the same outcome and must not be merged into a single rule. If the system logs rejection reasons for auditing, differing reasons may also be behavior that needs to be kept separate.

### 6.4. Preserving links between full and simplified tables

Do not erase the trace back to the original columns. Store the original rule IDs and corresponding simplified rules:

| Full rules | Simplified rule | Merge rationale |
|---|---|---|
| R1 | M1 | Not merged; only one accepted combination. |
| R2 | M2 | Not merged; action differs from remaining rules. |
| R3, R4 | M3 | C3 has no impact because code is already invalid per priority order. |
| R5, R6, R7, R8 | M4 | C2 and C3 have no impact when account is inactive. |

This linkage helps the team explain why the table was simplified and identify which test cases need review when priority order changes.

## 7. Converting rules into test cases

Each testable rule needs to be converted into one or more test cases. A test case must include concrete preconditions, input data, actions, and expected results.

From the full table in the example above, a test suite covering each combination can be created:

| Test case | Member active? | Code valid? | Meets threshold? | Expected result |
|---|---|---|---|---|
| TC-DT-01 (R1) | Y | Y | Y | Apply code and calculate discount. |
| TC-DT-02 (R2) | Y | Y | N | Reject due to threshold not met. |
| TC-DT-03 (R3) | Y | N | Y | Reject due to invalid/expired code. |
| TC-DT-04 (R4) | Y | N | N | Reject due to invalid/expired code per priority order. |
| TC-DT-05 (R5) | N | Y | Y | Reject due to inactive account. |
| TC-DT-06 (R6) | N | Y | N | Reject due to inactive account. |
| TC-DT-07 (R7) | N | N | Y | Reject due to inactive account. |
| TC-DT-08 (R8) | N | N | N | Reject due to inactive account. |

To make cases repeatably executable, concrete data must be specified. For example, for R1: ACTIVE member account, valid code, post-discount merchandise value is 600,000 currency units, no other promotions. Expected result must state code-accepted status and the discount formula/amount per confirmed program. For R2: keep account and code valid, change merchandise value to 499,999; expected result is rejection due to threshold not met.

### 7.1. Rule coverage and combination coverage

Two goals must be distinguished:

- **Simplified rule coverage:** having at least one representative case for each rule M1–M4.
- **Full combination coverage:** having a case for every feasible combination R1–R8.

A representative case for M4 proves behavior when the account is inactive for one specific dataset. It does not automatically prove all combinations R5–R8 if testing objectives require per-combination coverage. When the team wants to confirm that C2 and C3 truly have no impact, cases R5–R8 can be retained or a test subset selected matching the agreed risk level and coverage target.

Simplifying the table helps represent rules concisely; it does not automatically dictate the number of test cases to run. Test selection decisions must be based on coverage requirements, risk, condition independence, and execution cost.

### 7.2. Writing observable expected results

Avoid vague expected results like "code fails" or "system handles correctly". Write:

- Whether the code application status is accepted or not.
- Rejection reason per which rule.
- Error code or message content if specified by the contract.
- Discount amount and total after application if accepted.
- No unintended data changes when rejected.
- Evidence to collect such as order ID, API response, or promotion history.

If requirements have not defined the message or priority order, do not invent expected values. Record a clarification question and mark related test cases as not yet finalized.

## 8. Decision tables with multi-value conditions

Not every condition is just Y/N. For example, account status may be ACTIVE, LOCKED, or PENDING; payment method may be CARD, BANK_TRANSFER, or WALLET.

In that case, the theoretical number of combinations is calculated as the product of the number of values of each condition. If there are three conditions with 3, 2, and 4 values respectively, the full table has at most \(3 \times 2 \times 4 = 24\) combinations before feasibility assessment.

The approach remains similar:

1. Identify all valid values of each condition.
2. List full combinations within scope.
3. Record impossible combinations and justifications.
4. Fill in confirmed actions.
5. Check gaps, conflicts, and default rules.
6. Simplify columns with identical actions when conditions truly have no impact.

Do not merge multiple statuses merely because all of them lead to rejection. If ACTIVE, LOCKED, and PENDING produce different error codes, retry capabilities, or support actions, keep them as separate values.

For interval conditions, divide them into non-overlapping domains. For example, balance can be partitioned into "less than 0", "equal to 0", "greater than 0 and within limit", and "exceeds limit". Boundaries must use the exact confirmed operator, such as greater than versus greater than or equal to.

## 9. Impossible combinations and default rules

### 9.1. Impossible combinations

Some combinations cannot exist due to business constraints or system states. For example, an order cannot simultaneously be "not created" and "paid"; an account cannot simultaneously hold two mutually exclusive statuses at the same time.

For each infeasible combination:

- Record the rule ID or column.
- State the constraint making the combination impossible.
- Identify the source confirming the constraint.
- Do not create functional test cases for combinations that cannot be prepared, unless data integrity or system protection against malformed requests needs testing.

Do not exclude a combination just because it is rare. Rare cases can still occur and carry high risk.

### 9.2. Default rules

If requirements specify behavior for all remaining combinations, explicitly represent the default rule. For example: "All account types not in the permitted list are rejected." This rule must define the scope of remaining values and the specific action.

Do not use "else" or "other cases" to mask an unanalyzed data domain. If the remaining domain has multiple distinct behaviors, split it into separate rules.

## 10. Reviewing the table before and after simplification

### 10.1. Reviewing the full table

Before merging, verify:

- Conditions are relevant to the decision and clearly written.
- Each condition has a complete value domain.
- All theoretical combinations have been listed.
- Infeasible combinations have justification.
- Each feasible combination has a clear action or open question.
- Cases where multiple conditions fail simultaneously have been handled.
- Priority rules, if any, have been confirmed.
- No two rules conflict or overlap.
- No gaps or undetermined actions are hidden with blank cells.

### 10.2. Reviewing the simplified table

After merging, verify:

- Each simplified rule maps back to one or more full rules.
- Actions and business outcomes remain unchanged.
- Every "–" has justification showing the condition has no impact.
- No distinct error codes, messages, data effects, or audit requirements are lost.
- No combination is covered by two simplified columns with different actions.
- The full table can be reconstructed or traced back when needed.
- The test suite still meets the agreed coverage goal.

## 11. Common mistakes

- **Simplifying right after listing conditions:** unexamined combinations may vanish. Build and review the full table first.
- **Dropping columns because they seem rare:** infrequent situations with high impact may be missed. Evaluate likelihood and impact instead of excluding by intuition.
- **Using "–" for unknown data:** the table looks neat but hides requirement gaps. Record an open question and wait for confirmation.
- **Merging rules just because both reject:** they may return different reasons, error codes, or side effects. Merge only when complete behavior is identical.
- **Not defining priority order:** when multiple conditions fail, stakeholders may expect different reasons. Ask and record priority rules.
- **Confusing hard-to-prepare combinations with infeasible ones:** hard-to-create data can still represent a real scenario. Require business justification to mark something impossible.
- **Leaving action cells blank without convention:** readers do not know whether it means do not execute or not yet defined. Define symbols and clearly list open questions.
- **Treating the simplified table as a complete test case list:** one generalized rule can represent multiple original combinations. Define coverage targets before deciding the number of cases.
- **Not saving links between original and simplified rules:** when requirements change, the team struggles to tell which combinations are affected. Retain rule IDs and merge history.

## 12. Handover checklist

Before handing over the decision table and test suite, confirm:

- The decision scope being modeled is clear.
- Conditions are extracted from confirmed requirements or rules.
- Each condition has defined values and data domains.
- The full table lists all theoretical combinations in scope.
- Infeasible combinations have reasons and confirmation sources.
- Every feasible combination has an action or open-question status.
- Priority order when multiple conditions fail has been confirmed.
- Conventions for Y/N, X, blank cells, and "–" are explained.
- The full table has no gaps or conflicting actions.
- Simplification only merges rules with identical behavior.
- Every "–" has justification.
- Links exist between full rules and simplified rules.
- Test cases have clear preconditions, data, actions, and expected results.
- Rule coverage versus per-combination coverage target is defined.
- Assumptions, risks, and unresolved questions are recorded separately.

## 13. Practical principles

Start with a clearly scoped business decision, identify the conditions and their values, and list all combinations before filling in actions. Evaluate each combination for feasibility, determine outcomes from confirmed rules, and clarify every gap. Only when the full table is consistent should you merge columns sharing identical behavior and replace non-impacting conditions with "–".

The full table lets the team see every combination that needs consideration; the simplified table presents rules more concisely. Preserving links between both tables and clearly defining coverage goals enables turning rules into justified test cases, avoiding missed critical scenarios, and maintaining traceability when requirements change.