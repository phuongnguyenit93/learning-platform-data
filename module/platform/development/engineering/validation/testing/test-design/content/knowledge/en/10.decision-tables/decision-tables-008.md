# Cause-Effect Modeling and Logic Constraints

When a feature depends on multiple conditions, simply listing individual inputs is often insufficient to describe behavior. Outcomes can vary according to how conditions combine, which condition takes precedence, and which combinations are allowed to occur. **Cause-effect modeling** helps represent logical relationships from input conditions to outcomes. **Logic constraints** help eliminate impossible combinations or specify conditions that must be simultaneously true or mutually exclusive.

From that model, testers can build decision tables, determine rules to cover, and create test cases with clear expected results. This approach is especially useful for multi-condition business rules such as authentication, fee calculation, access permissions, approvals, payments, and order processing.

After this lesson, learners will be able to:

- Distinguish causes, effects, conditions, and actions in a business rule.
- Represent AND, OR, NOT relationships and constraints between conditions.
- Identify valid, invalid, mutually exclusive, and mutually dependent combinations.
- Convert a cause-effect model into a decision table.
- Simplify the table while keeping meaningful rules and creating traceable test cases.
- Check completeness, consistency, and verifiability of the model.

## 1. Causes and effects in test design

In cause-effect graphing, a **cause** is an input condition or event that can influence behavior; an **effect** is an observable output or action produced by those conditions.

For example, with an ATM cash withdrawal feature:

- Causes may be valid card, correct PIN, active account, valid requested amount, sufficient balance, daily limit not exceeded, and sufficient ATM cash.
- Effects may be transaction accepted, cash dispensed, account debited, or request rejected.

The model does not merely record "input A produces output B". It expresses which conditions must hold simultaneously, where only one condition needs to hold, which condition negates a branch, and which conditions cannot occur together.

### 1.1. Distinguishing causes, effects, and actions

| Component | Meaning | Cash withdrawal example |
|---|---|---|
| Cause | Condition or event being evaluated | Correct PIN; account is active |
| Effect | Logical state or output arising | Transaction allowed; request rejected |
| Action | Operation system executes once effect is determined | Dispense cash; debit account; return error code |
| Constraint | Rule restricting combinations or relationships among conditions/effects | Cannot both dispense cash and reject the same transaction |

Causes are usually expressed as true/false conditions so a table can be built. If an input has multiple values, convert them into clear business conditions. For example, instead of using the cause "withdrawal amount", create the condition `amountValid` indicating a positive amount, an exact denomination multiple, and within the per-transaction limit.

### 1.2. Defining scope and assumptions before modeling

A model is trustworthy only when scope and rules are confirmed. For the ATM example in this lesson, assume:

1. Each withdrawal is an individual transaction with no transaction fee.
2. Only positive amounts matching ATM-supported denominations and within the per-transaction limit are accepted.
3. Balance must be sufficient for the full requested amount.
4. Remaining daily withdrawal limit must be sufficient.
5. ATM must hold enough cash to dispense the full amount.
6. Only when all conditions are valid does the system dispense cash and debit the account.
7. To illustrate a precedence table, the system returns the first rejection reason following the check order stated later.

These are illustrative rules, not a universal specification for every ATM. Real systems may have fees, card-type limits, extra verification, disclosure policies, and differing hardware-error handling. Those differences must be incorporated into the model when within product scope.

## 2. Representing logical relationships

Cause-effect models typically use logical operators to describe how multiple conditions produce outcomes.

### 2.1. AND — all conditions must be true

`A AND B` is true only when both A and B are true. In business logic, this represents "must be satisfied simultaneously" conditions.

Example: a transaction is permitted only when the card is valid **and** the PIN is correct **and** the account is active.

| A | B | A AND B |
|---|---|---|
| False | False | False |
| False | True | False |
| True | False | False |
| True | True | True |

When multiple mandatory conditions exist, if even one condition is false, the permission result must be false.

### 2.2. OR — at least one condition is true

`A OR B` is true when at least one of the two conditions is true. Standard logical OR is inclusive OR: if both A and B are true, the expression remains true.

Example: a user can verify via email **or** phone number; if policy permits registering both methods, the case where both are true remains valid.

| A | B | A OR B |
|---|---|---|
| False | False | False |
| False | True | True |
| True | False | True |
| True | True | True |

If business logic requires "only one of the two", inclusive OR is insufficient; XOR or a mutual-exclusion constraint is needed with its exact meaning defined.

### 2.3. NOT — negating a condition

`NOT A` inverts the logical value of A. If `accountActive` represents an active account, then `NOT accountActive` represents an inactive account.

NOT commonly appears in rejection conditions, exceptions, or missing-data cases. When naming variables, use affirmative names like `accountActive` and express negation in the expression. Avoid nested negative names like `notInvalid`, which easily mislead readers.

### 2.4. Combining multiple logical operators

Example condition for allowing withdrawal:

```text
withdrawalAllowed = cardValid
                    AND pinValid
                    AND accountActive
                    AND amountValid
                    AND balanceSufficient
                    AND dailyLimitAvailable
                    AND atmCashSufficient
```

The expression above indicates all conditions must be true. The rejection outcome is the negation of the entire expression:

```text
withdrawalRejected = NOT withdrawalAllowed
```

By De Morgan's law, negating an AND is equivalent to ORing the negated conditions:

```text
NOT (A AND B AND C)
    = (NOT A) OR (NOT B) OR (NOT C)
```

This confirms that a transaction is rejected if at least one mandatory condition is unsatisfied. However, this expression only indicates an error exists; it does not yet decide which reason the system will display when multiple conditions fail together. Message priority order must be modeled separately if required by the business.

## 3. Logic constraints between causes

Not every true/false combination can occur in reality. Logic constraints eliminate invalid combinations or express dependencies between conditions. Some cause-effect graphing references use symbols E, I, O, and R; naming or notation may differ across texts and tools. Document the exact definitions used in the project.

### 3.1. E — Exclusive: mutually exclusive

An Exclusive constraint means **at most one** cause in the group can be true at the same time. It does not mean one cause must be true.

Example: an order can select at most one active shipping method, such as standard or express shipping. If neither method is selected, the system may prompt the user to choose; thus the case where both are false can still occur.

For A and B, the exclusive constraint forbids A and B from both being true:

```text
NOT (A AND B)
```

### 3.2. I — Inclusive: at least one must be true

An Inclusive constraint requires **at least one** cause in the group to be true. Multiple causes may be true simultaneously.

Example: a profile must have at least one contact method, email or phone number. A user may provide both.

For A and B:

```text
A OR B
```

### 3.3. O — One and only one: exactly one

This constraint requires **exactly one** cause in the group to be true. It combines "at least one" and "at most one".

Example: a request has only one primary ID type selected: passport number or national ID. If both are selected or neither is selected, the data is invalid per the illustrative rule.

For A and B:

```text
(A OR B) AND NOT (A AND B)
```

### 3.4. R — Requires: mandatory dependency

A Requires constraint indicates that if one cause is true, another cause must also be true.

Example: if the user selects a student discount, student status must be verified.

```text
studentDiscountSelected -> studentStatusVerified
```

If the discount is not selected, verification status may be true or false depending on rules. Therefore, Requires does not mean the two conditions always share the same value.

### 3.5. Constraint comparison table

| Constraint | Condition | Allows both true? | Allows both false? |
|---|---|---|---|
| Exclusive (E) | At most one true | No | Yes |
| Inclusive (I) | At least one true | Yes | No |
| One and only one (O) | Exactly one true | No | No |
| Requires (R) | If A is true, B must be true | Yes, if A and B true | Yes, if A false and B false |

With Requires, the case A true / B false is forbidden; remaining combinations are allowed under this constraint alone. Other constraints or business rules may still eliminate additional combinations.

## 4. Constraints between effects

Besides input conditions, effects may also have mandatory relationships. For example, in an ATM transaction:

- If cash is dispensed, the transaction must be debited for the exact amount.
- If the transaction is rejected, no cash may be dispensed.
- Cash cannot be both dispensed and a rejection result returned for the same transaction.
- If the system reports success, there must be a transaction ID or confirmation evidence per contract.

Some relationships can be expressed as:

```text
cashDispensed -> accountDebited
withdrawalRejected -> NOT cashDispensed
withdrawalRejected -> NOT accountDebited
```

Constraints between effects help verify action consistency. An API response reporting rejection while the account is still debited violates the logical relationship, even if the right error code is returned.

## 5. Building a cause-effect model step by step

A useful model must be built from verifiable rules, not from guesses about how source code works.

### 5.1. Step 1: define scope and outputs to test

Select a specific feature or decision. Identify meaningful outputs: accept/reject, amount, status, message, auxiliary actions, or emitted events.

For the ATM example, the scope is deciding whether to allow a withdrawal request and whether to dispense cash / debit the account. Issues such as PIN change, card capture, hardware failures, or post-incident refunds are out of scope unless added to requirements.

### 5.2. Step 2: extract causes

Break requirement statements into simple conditions evaluable as true or false. For the example:

| ID | Cause | True means |
|---|---|---|
| C1 | `cardValid` | Card is valid and accepted by the system |
| C2 | `pinValid` | PIN matches the card in use |
| C3 | `accountActive` | Account is active |
| C4 | `amountValid` | Amount is positive, matches denomination, and within per-transaction limit |
| C5 | `balanceSufficient` | Balance is sufficient for the requested amount |
| C6 | `dailyLimitAvailable` | Remaining daily limit suffices for the requested amount |
| C7 | `atmCashSufficient` | ATM holds enough cash to dispense the full amount |

One cause should express one clear condition. If `amountValid` bundles multiple rules such as positive amount, exact denomination, and within limit, it can be split into smaller causes if each error needs separate testing.

### 5.3. Step 3: identify effects

| ID | Effect | What to observe |
|---|---|---|
| E1 | `withdrawalAllowed` | Transaction is accepted |
| E2 | `cashDispensed` | ATM dispenses exact requested amount |
| E3 | `accountDebited` | Account is debited exact amount |
| E4 | `withdrawalRejected` | Transaction is rejected |

If individual rejection reasons need testing, effects such as `invalidCard`, `invalidPin`, `accountBlocked`, `invalidAmount`, `insufficientBalance`, `dailyLimitExceeded`, and `atmInsufficientCash` can be added. Then priority rules or reporting multiple errors simultaneously must be defined.

### 5.4. Step 4: connect causes to effects

In the simple example, the transaction is permitted only when all C1 through C7 are true:

```text
E1 = C1 AND C2 AND C3 AND C4 AND C5 AND C6 AND C7
E4 = NOT E1
E2 = E1
E3 = E1
```

The relationships `E2 = E1` and `E3 = E1` reflect the example's assumption that accepting the transaction leads to both dispensing cash and debiting the account. Real systems may have intermediate states or compensating mechanisms when cash-dispensing hardware fails. If so, model states and events separately rather than bundling everything into one effect.

Logic diagram:

```mermaid
flowchart LR
    C1[ C1: Card valid ] --> G[AND]
    C2[ C2: PIN correct ] --> G
    C3[ C3: Account active ] --> G
    C4[ C4: Amount valid ] --> G
    C5[ C5: Sufficient balance ] --> G
    C6[ C6: Daily limit available ] --> G
    C7[ C7: ATM cash sufficient ] --> G
    G --> E1[Allow transaction]
    G --> E2[Dispense cash and debit]
    G --> N[NOT]
    N --> E3[Reject transaction]
```

The diagram shows logical relationships, not function call order or software architecture. If processing precedence needs describing, use a decision table or separate flow model.

### 5.5. Step 5: identify constraints and impossible combinations

Review causes for exclusive, dependent, or mandatory relationships. Example:

- `pinValid` being true is meaningful only when the card is recognized; if the card is invalid, PIN verification is not performed. This is an evaluation-order/condition relationship, not necessarily an input data constraint.
- If `cashDispensed` is true, `accountDebited` must be true per the example's rules.
- `withdrawalRejected` and `withdrawalAllowed` cannot both be true.
- `cashDispensed` and `withdrawalRejected` cannot both be true.

Distinguish **combinations impossible in data** from **conditions not evaluated due to processing order**. For instance, a valid PIN may exist in authentication data yet the system never checks the PIN if the card is rejected at the first step. Do not assign `pinValid = false` merely because the verification step has not run; use a "not applicable / unevaluated" state if the model needs to distinguish it.

## 6. Converting the model into a decision table

A decision table lists combinations of conditions and corresponding actions. It helps check whether the model omits cases, produces conflicting results, or includes invalid combinations.

### 6.1. Full decision tables and reduced tables

With `n` independent Boolean conditions, there are at most \(2^n\) combinations. Seven causes C1-C7 can produce 128 combinations. When multiple mandatory conditions must hold simultaneously, it is not always necessary to write 128 separate columns. A reduced table can use `—` to indicate a condition does not affect that rule or does not need consideration after a rejection result is determined.

However, reduce only with justification. Do not use `—` to mask a condition on which the actual outcome still depends.

### 6.2. Precedence-ordered decision table

To illustrate the first rejection reason, assume the system checks in order: card, PIN, account status, amount, balance, daily limit, then ATM cash. Once one condition fails, later conditions are not considered when choosing the returned reason.

| Condition / Action | R1 | R2 | R3 | R4 | R5 | R6 | R7 | R8 |
|---|---|---|---|---|---|---|---|---|
| C1. Card valid? | No | Yes | Yes | Yes | Yes | Yes | Yes | Yes |
| C2. PIN correct? | — | No | Yes | Yes | Yes | Yes | Yes | Yes |
| C3. Account active? | — | — | No | Yes | Yes | Yes | Yes | Yes |
| C4. Amount valid? | — | — | — | No | Yes | Yes | Yes | Yes |
| C5. Sufficient balance? | — | — | — | — | No | Yes | Yes | Yes |
| C6. Daily limit available? | — | — | — | — | — | No | Yes | Yes |
| C7. ATM cash sufficient? | — | — | — | — | — | — | No | Yes |
| **Actions** | | | | | | | | |
| Reject transaction | X | X | X | X | X | X | X |  |
| Reason | Invalid card | Wrong PIN | Account inactive | Invalid amount | Insufficient balance | Daily limit exceeded | ATM out of cash | — |
| Dispense cash | | | | | | | | X |
| Debit account | | | | | | | | X |

In the table, `—` means later conditions do not affect the decision already determined by the preceding failed condition. This table shows **message precedence**, not all errors that might exist in the same request. If the product wants to return a list of multiple errors at once, model outcomes differently.

### 6.3. Non-prioritized decision table

If the system needs only an allow/reject decision without choosing a single reason, a general table can be used:

| Condition | R1: all valid | R2: at least one condition false |
|---|---|---|
| C1 through C7 all true | Yes | No |
| At least one of C1 through C7 false | No | Yes |
| **Allow transaction** | Yes | No |
| **Reject transaction** | No | Yes |

This reduced table suits binary decisions, yet is insufficient for testing rejection reasons. When each error branch needs verification, use the precedence table above or add separate rules.

## 7. Creating test cases from the decision table

Each rule column can generate one test case or a group of tests. Test cases should set up conditions so only the rule under test varies, while verifying outcomes and side effects.

| ID | Rule | Data / preconditions | Expected result |
|---|---|---|---|
| TC-ATM-001 | R1 | Invalid card; other conditions may be true | Reject with invalid card reason; no cash dispensed, no debit |
| TC-ATM-002 | R2 | Valid card; wrong PIN | Reject with wrong PIN reason; no cash dispensed, no debit |
| TC-ATM-003 | R3 | Valid card; correct PIN; inactive account | Reject because account is inactive |
| TC-ATM-004 | R4 | Card, PIN, and account valid; amount 0 or wrong denomination | Reject because amount is invalid |
| TC-ATM-005 | R5 | Prior conditions valid; balance less than requested amount | Reject due to insufficient balance; balance unchanged |
| TC-ATM-006 | R6 | Prior conditions valid; remaining limit less than requested amount | Reject because daily limit exceeded |
| TC-ATM-007 | R7 | Prior conditions valid; ATM lacks cash | Reject because ATM lacks cash; account not debited |
| TC-ATM-008 | R8 | All C1-C7 true | Dispense exact amount and debit exactly once for exact amount |

### 7.1. Verifying secondary outcomes and invariants

Do not check only the reason or response code. For every rejection case, verify:

- No cash dispensed.
- Account not debited.
- No successful transaction created.
- Limits or balances not modified outside rules.
- Appropriate reason and state logged per contract.

For success cases, verify that dispensed amount and debited amount match, the transaction is recorded exactly once, and the post-transaction account state is correct.

### 7.2. Covering each condition independently

In a precedence table, a test for R1 may not evaluate PIN or balance. That does not mean those conditions have been tested for both values. Ensure each cause has at least one test demonstrating true and one test demonstrating false in a context where the condition is evaluated.

For example, C5 `balanceSufficient` must be tested when C1-C4 are all true. If C1 is false, the rejection result is decided earlier and that test provides no evidence of how the system handles balance.

## 8. Logic constraints and validating model correctness

After building the table, review whether rules properly cover the domain without conflicts.

### 8.1. Checking prohibited combinations

Example: a profile has two primary identification choices A and B, requiring exactly one choice:

| A | B | Valid under constraint O? |
|---|---|---|
| False | False | No |
| False | True | Yes |
| True | False | Yes |
| True | True | No |

If a decision table has a rule allowing both choices to be true together, revise it because that rule contradicts constraint O.

### 8.2. Checking dependencies

With `discountSelected -> membershipVerified`, the combination `discountSelected = true` and `membershipVerified = false` is invalid. The remaining combinations can still be valid under this constraint alone.

When creating tests, cover all of:

- Discount selected and member verified: process per rule.
- Discount selected but unverified: reject or prompt for verification.
- Discount not selected, verification status true or false: do not apply discount.

### 8.3. Checking completeness and conflicts

Questions to review:

- Does every valid in-scope combination have a handling rule?
- Is any combination assigned two opposing actions?
- Does any outcome impossible under constraints still appear in the table?
- Does any condition never affect the outcome because it is masked by another condition?
- Do rules overlap and produce two different outcomes?
- Do unmentioned cases have clear default behavior?

A table may cover every listed column yet still omit an important business combination. Compare the table with requirements and business domain experts, rather than checking form alone.

## 9. Simplifying tables without losing testing intent

When there are many conditions, combinations grow rapidly. Tables can be reduced by merging columns that share identical actions and differ only in conditions that do not affect the outcome.

For example, if a transaction is already rejected due to an invalid card, conditions for PIN, balance, and limit do not affect the first rejection reason. `—` can be used in those columns per confirmed priority order.

However:

- Do not merge two columns if actions or secondary outcomes differ.
- Do not drop a condition merely because it has not changed outcomes in existing tests.
- Do not use `—` when a condition genuinely needs evaluation for safety or logging.
- Keep boundary and high-risk cases even when the table can be logically simplified.
- State reduction criteria clearly: identical actions, identical post-state, and identical observable outcomes.

Reducing a table is a way to represent rules more concisely; it is not a license to shrink test scope without analysis.

## 10. Combining cause-effect modeling with other techniques

Cause-effect modeling does not replace other design techniques. It clarifies logic; other techniques help pick data and check additional aspects.

| Technique | How to combine |
|---|---|
| Equivalence partitioning | Pick representative values for causes with multi-partition data domains |
| Boundary value analysis | Check thresholds within a cause, such as balance just sufficient or amount right at limit |
| Decision tables | Convert cause-effect combinations into rules and test cases |
| State transition testing | Add event history when outcomes depend on account or transaction state |
| White-box testing | Cross-check logical conditions in the model against branches and expressions in code |
| Risk-based testing | Prioritize combinations that can cause financial loss, wrong permissions, or unauthorized data changes |

For example, C5 `balanceSufficient` can be tested with boundary values: balance 1 currency unit below, equal to, and 1 unit above the withdrawal amount. C6 `dailyLimitAvailable` can be combined with same-day transaction history state. Both give the model concrete data and make tests more meaningful.

## 11. Common mistakes when modeling

**Bundling too many conditions into one oversized cause.** If `amountValid` bundles positive amount, exact denomination, and under limit, a failed test makes it hard to tell which rule broke. Split smaller when individual conditions need testing.

**Confusing inclusive OR with XOR.** OR permits both conditions true simultaneously; XOR requires strictly one. Read "or" carefully in business language and confirm whether choosing both is valid.

**Treating unevaluated conditions as false.** In ordered flows, a later condition may not have run. Use "not applicable / unevaluated" when distinguishing from False is necessary.

**Failing to model error precedence.** Multiple conditions failing simultaneously can produce multiple messages. If the product returns only one reason, precedence order must be clear and tested.

**Ignoring secondary outcomes.** Returning the right error code yet still debiting or updating state is a defect. Verify related actions and invariants.

**Building a full table without checking infeasible combinations.** Impossible columns clutter tables and can produce meaningless tests. Record constraints and exclude with justification.

**Simplifying too early.** Merging columns before understanding each rule can hide differences. Build the full table or list critical combinations first, then simplify.

**Copying logic from source code as the oracle.** The model must reflect confirmed rules. Use code for structural insight, never letting a bug in code become the business rule.

## 12. Model review checklist

Before using the model to generate tests, check:

- Are feature scope and assumptions explicitly stated?
- Can each cause be clearly evaluated as true or false?
- Is each effect observable or verifiable?
- Do AND, OR, NOT relationships accurately reflect business wording?
- Has inclusive OR been distinguished from strictly-one requirements?
- Are E, I, O, R constraints clearly defined in the documentation?
- Have impossible combinations been distinguished from unevaluated conditions?
- Are there any conflicting effects or actions?
- Has priority order when multiple conditions fail together been defined?
- Does the decision table cover all important rules and exclude infeasible combinations with justification?
- Does each rule have at least one test and traceability links?
- Do tests verify state and side effects, not only the primary response?

## 13. Knowledge self-check

1. A profile requires an email or a phone number, and permits providing both. Should OR or XOR be used? Why?
2. A user may apply a student discount only when student status is verified. Which constraint is this?
3. In the ATM decision table, if the card is invalid, PIN and balance conditions are marked `—`. Does that mean they are false?
4. Why is `NOT (A AND B)` equivalent to `(NOT A) OR (NOT B)`?
5. A transaction is rejected with the right error code, yet the account is still debited. Which relationship must the model check?
6. When can multiple columns of a decision table be simplified into one rule?

**Suggested answers:**

1. Use inclusive OR because at least one method must be present and both being true is still allowed. XOR would exclude the case where both are provided.
2. Requires: if the discount is selected, student status must be verified.
3. No. `—` denotes that the condition does not affect the already-decided rule or does not yet need evaluation due to precedence order; it does not assert a False value.
4. This is De Morgan's law: the negation of "both A and B are true" is "at least one of A or B is false".
5. When a transaction is rejected, no cash may be dispensed and no debit may occur; the relationship between the rejection effect and auxiliary actions must be checked.
6. When columns differ only in conditions that do not affect actions, outcomes, and post-state; merging must have justification and not drop risks needing testing.

## 14. Key takeaways for cause-effect modeling

- Causes are input conditions; effects are observable outputs or actions.
- AND requires all conditions true; inclusive OR requires at least one true; NOT negates a condition.
- Exclusive is at most one true; Inclusive is at least one true; One and only one is exactly one true; Requires expresses mandatory dependency.
- Constraints help eliminate infeasible combinations and uncover rule conflicts.
- Cause-effect models can be converted into decision tables and traceable test cases.
- Distinguish false conditions from unevaluated conditions; model precedence order if the product needs a single rejection reason.
- Verify primary outcomes, states, and side effects to ensure consistency.