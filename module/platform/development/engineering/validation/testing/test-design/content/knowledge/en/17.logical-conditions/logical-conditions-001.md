# Simple Conditions and Compound Decisions

In **VALIDATION_TESTING_TEST_DESIGN**, a business decision is typically determined by one or more conditions. For example, a user is only allowed to download an invoice when the account is active, the user is the order owner or has billing permission, and the account is not locked. If tests only check each condition individually without considering how they combine, they may miss logic defects that cause the system to incorrectly allow or deny access.

A simple condition is a Boolean expression that evaluates to true or false. A compound decision combines multiple simple conditions using logical operators such as AND, OR, and NOT. Test design must identify each condition, how they combine, operator precedence, and expected results for important combinations.

After this lesson, learners can:

- Distinguish between simple conditions, atomic conditions, and compound decisions.
- Read and interpret AND, OR, NOT operators and conditional expressions.
- Use truth tables to verify Boolean combinations.
- Translate business wording into logical expressions with explicit parentheses.
- Design tests for individual conditions and for the overall decision outcome.
- Distinguish between condition coverage, decision coverage, condition/decision coverage, and MC/DC.
- Combine logical condition testing with equivalence partitioning, boundary value analysis, and decision tables.
- Identify missing, ambiguous, incorrectly negated, or unknown-value conditions.

## 1. Simple Conditions and Compound Decisions

A condition is an expression that can be evaluated to true or false within a defined context. Conditions are usually built from data, comparisons, or states:

- Quantity is greater than 0.
- Account is active.
- Transaction has been paid.
- Expiration date is greater than or equal to the current date.
- User has approval permission.

Example:

~~~text
quantity > 0
accountStatus = ACTIVE
paymentStatus = CAPTURED
~~~

Each of the expressions above is a simple condition within the scope of its respective rule. When multiple conditions are combined, we get a compound decision:

~~~text
quantity > 0 AND accountStatus = ACTIVE
~~~

The decision returns true only when both the quantity is valid and the account is active.

### Atomic Conditions and Simple Conditions

In test design, "atomic condition" can be used to refer to the smallest Boolean component considered independently within an expression. Example:

~~~text
amount >= 500000 AND memberLevel = GOLD
~~~

The two atomic conditions are:

- C1: amount is greater than or equal to 500,000.
- C2: memberLevel equals GOLD.

Each atomic condition can be independently evaluated as true or false. A simple condition sometimes contains multiple data details, such as comparing a field against a threshold; what matters is accurately identifying the Boolean components that can change the decision.

### Decision

A decision is the final Boolean expression used to select an action or processing branch. Example:

~~~text
CAN_REFUND = paymentCaptured AND refundWindowOpen AND hasRefundPermission
~~~

If the decision is true, the system allows the refund request. If false, the system rejects it or follows another branch according to policy.

Each input condition should not be called a decision outcome. Distinguish between:

- Condition: a factor being evaluated.
- Decision: the combined result of the conditions.
- Action: what the system executes based on the decision outcome.

## 2. Basic Logical Operators

Logical operators determine how conditions are combined. It is necessary to understand the exact truth tables before turning requirements into tests.

### AND — All Conditions Are True

The expression A AND B is true only when both A and B are true.

| A | B | A AND B |
|---|---|---|
| False | False | False |
| False | True | False |
| True | False | False |
| True | True | True |

For example, a refund request is accepted only when payment has been captured **and** the request is within the refund window:

~~~text
ALLOW_REFUND = paymentCaptured AND refundWindowOpen
~~~

If even one condition is false, the final decision is false.

### OR — At Least One Condition Is True

The expression A OR B is true when at least one of the two conditions is true. Standard OR is inclusive OR: if both A and B are true, the result is still true.

| A | B | A OR B |
|---|---|---|
| False | False | False |
| False | True | True |
| True | False | True |
| True | True | True |

For example, a user may be allowed to view a report if they are an administrator **or** the report owner:

~~~text
CAN_VIEW = isAdmin OR isOwner
~~~

If the user is both an administrator and the owner, the decision is still true.

### NOT — Negating a Condition

NOT inverts the true/false value of a condition:

| A | NOT A |
|---|---|
| False | True |
| True | False |

Example:

~~~text
CAN_LOGIN = credentialsValid AND NOT accountLocked
~~~

A locked account makes NOT accountLocked false, and the login decision is rejected.

### XOR — Exactly One Condition Is True

XOR (exclusive OR) is true when only one of the two conditions is true:

| A | B | A XOR B |
|---|---|---|
| False | False | False |
| False | True | True |
| True | False | True |
| True | True | False |

Only use XOR when the business rule genuinely requires "exactly one". A phrase like "A or B" is usually interpreted as inclusive OR and does not automatically mean XOR.

For example, a form may require the user to choose exactly one of two delivery methods. If selecting both or selecting neither is rejected, the rule can be described using XOR.

### Implication

A rule stating "if A then B must hold" can be represented as:

~~~text
A => B
~~~

This expression is equivalent to:

~~~text
NOT A OR B
~~~

Truth table:

| A | B | A => B |
|---|---|---|
| False | False | True |
| False | True | True |
| True | False | False |
| True | True | True |

For example, if the customer type is business, a tax ID must be provided:

~~~text
customerType = BUSINESS => taxIdPresent
~~~

When the customer is an individual, this condition does not require taxId. When the customer is a business but taxId is missing, the rule is violated.

## 3. Combining Multiple Conditions and Using Parentheses

Compound decisions can contain multiple operators. Parentheses determine which group of conditions is evaluated together and help prevent misunderstandings.

Example:

~~~text
CAN_DOWNLOAD =
    accountActive
    AND (isOrderOwner OR hasBillingPermission)
    AND NOT accountLocked
~~~

Interpretation:

1. The account must be active.
2. The user must be the order owner or have billing permission.
3. The account must not be locked.

All three requirements must be satisfied. In the middle group, only one of the two permission conditions needs to be true.

### Operator Precedence

In many programming languages and common logical expressions, operator precedence is typically:

1. NOT.
2. AND.
3. OR.

However, requirements documents and tools may use different syntax. When writing tests, use explicit parentheses rather than relying on readers remembering operator precedence.

The following two expressions can produce different results:

~~~text
A OR (B AND C)
(A OR B) AND C
~~~

With A = True, B = False, C = False:

- A OR (B AND C) = True.
- (A OR B) AND C = False.

If the requirement does not specify condition grouping, clarify it before locking down the expected result.

### De Morgan's Laws

When negating a group of conditions, the operator must be flipped:

~~~text
NOT (A AND B) = (NOT A) OR (NOT B)
NOT (A OR B) = (NOT A) AND (NOT B)
~~~

Example:

~~~text
NOT (isAdmin OR isOwner)
~~~

is equivalent to:

~~~text
NOT isAdmin AND NOT isOwner
~~~

This means the user is neither an administrator nor an owner. Negating only one of the two conditions changes the logic.

## 4. Translating Business Requirements into Logical Expressions

Do not write an expression before determining the exact meaning of the wording. Break the requirement down into verifiable conditions.

### Step 1: Identify the Action Being Decided

For example: the system decides whether to allow downloading an invoice.

### Step 2: Separate Atomic Conditions

From the requirement:

"A user is allowed to download an invoice only if the account is active, the user is the order owner or has billing permission, and the account is not locked."

Separate into:

- C1: Is the account active?
- C2: Is the user the order owner?
- C3: Does the user have billing permission?
- C4: Is the account locked?

### Step 3: Determine Operators and Condition Grouping

Expression:

~~~text
ALLOW_DOWNLOAD = C1 AND (C2 OR C3) AND NOT C4
~~~

### Step 4: Identify the Data Source for Each Condition

| Condition ID | Condition | Data Source or Determination Method |
|---|---|---|
| C1 | Account is active | Account status |
| C2 | User is order owner | Relationship between userId and order.customerId |
| C3 | Has billing permission | Granted permission or role |
| C4 | Account is locked | Lock flag or lock status |

Data sources must be clear so tests can prepare initial states and observe results.

### Step 5: Define Outcomes and Actions

- If ALLOW_DOWNLOAD is true: allow downloading the exact invoice for the order.
- If ALLOW_DOWNLOAD is false: deny according to the contract.
- When denied: do not expose invoice data and do not record a successful download count.

If different false conditions have different reasons or error codes, add decision rules or a decision table to specify the order and content of responses.

### Step 6: Confirm Ambiguous Wording

Words such as "and", "or", "unless", "only if", "at least one", and "exactly one" carry different logical meanings. For example:

- "A and B" usually corresponds to AND.
- "A or B" is usually inclusive OR.
- "Exactly one of A and B" corresponds to XOR.
- "Only if A" usually describes A as a necessary condition; clarify whether it is also a sufficient condition.
- "If A then B" corresponds to A implies B.

Do not translate wording mechanically if the business context could carry a different meaning. Confirm with the requirement owner when needed.

## 5. Truth Tables for Compound Decisions

A truth table lists the true/false combinations of atomic conditions and the decision outcome. It is a useful tool to check whether an expression is interpreted consistently.

Consider the expression:

~~~text
D = A AND (B OR C)
~~~

Where:

- A: Account is active.
- B: User is the owner.
- C: User has delegated permission.
- D: Allow performing the action.

### Full Truth Table

| A | B | C | B OR C | D = A AND (B OR C) |
|---|---|---|---|---|
| False | False | False | False | False |
| False | False | True | True | False |
| False | True | False | True | False |
| False | True | True | True | False |
| True | False | False | False | False |
| True | False | True | True | True |
| True | True | False | True | True |
| True | True | True | True | True |

The table has \(2^3 = 8\) combinations because there are three independent Boolean conditions. The true outcome appears only when A is true and at least one of B or C is true.

### Reading the Table to Detect Logic Defects

If the implementation allows access when A is false and B is true, condition A may have been omitted. If the implementation denies access when A is true, B is false, and C is true, OR may have been mistakenly written as AND or condition C may not be evaluated.

Truth tables also help identify cases that are equivalent in outcome. However, combinations with the same outcome may still need separate tests to cover each atomic condition.

### When the Number of Conditions Increases

With n Boolean conditions, the full table has \(2^n\) rows. Eight conditions produce 256 combinations; 12 conditions produce 4,096 combinations. It is not always necessary to run every row if objectives and risks allow using another coverage criterion.

Before reducing combinations, determine:

- Which conditions are independent and which are dependent?
- Are there impossible combinations?
- Are there conditions that have no effect in a particular branch?
- Which risks require full or specialized testing?

## 6. Designing Tests for Simple Conditions and Compound Decisions

A logic test suite needs to prove both the component conditions and the final decision. There are several commonly used coverage levels.

### Condition Coverage

Each atomic condition must take the value True at least once and False at least once across the test suite.

For D = A AND (B OR C), ensure A, B, and C are each observed at both values.

Condition coverage does not automatically guarantee that decision D has received both True and False. For example, a test suite may toggle every individual condition while, due to how they are combined, the decision outcome remains only False.

### Decision Coverage

The overall decision must take both outcomes:

- True: the allow branch or action is executed.
- False: the deny branch or non-execution path is taken.

Decision coverage verifies both outcome branches, but does not prove that every atomic condition affects the decision.

### Condition/Decision Coverage

Condition/decision coverage combines the two requirements:

- Every atomic condition is observed at both True and False.
- The overall decision is observed at both True and False.

This is a useful coverage level for many business rules. However, for complex expressions, it still may not prove that each condition independently changes the decision.

### MC/DC — Modified Condition/Decision Coverage

MC/DC requires proving that each atomic condition can independently change the decision outcome while the remaining conditions are held appropriately to isolate its effect.

For:

~~~text
D = A AND (B OR C)
~~~

The following four combinations can be used:

| Test | A | B | C | D | Condition Proven |
|---|---|---|---|---|---|
| T1 | True | True | False | True | Baseline |
| T2 | False | True | False | False | A changes independently relative to T1 |
| T3 | True | False | False | False | B changes independently relative to T1 |
| T4 | True | False | True | True | C changes independently relative to T3 |

Proof pairs:

- A: T1 and T2; B and C held constant, changing A changes D.
- B: T1 and T3; A and C held constant, changing B changes D.
- C: T3 and T4; A and B held constant, changing C changes D.

These four tests also make every condition take both True and False, while D takes both True and False. They cover the independent effects of each condition in the illustrative expression without needing to run all eight combinations.

MC/DC is commonly used when risks or industry standards require a high level of logical verification. Not every project needs MC/DC; choosing a coverage level must be based on the consequences of a wrong decision, contractual requirements, and applicable standards.

## 7. Practical Example: Invoice Download Permission Decision

Suppose the policy is:

- The account must be active.
- The user must be the order owner or have billing permission.
- The account must not be locked.

Expression:

~~~text
ALLOW_DOWNLOAD = ACTIVE AND (OWNER OR BILLING_PERMISSION) AND NOT LOCKED
~~~

### Representative Logic Test Suite

| Test ID | ACTIVE | OWNER | BILLING_PERMISSION | LOCKED | Expected |
|---|---|---|---|---|---|
| TC-LOG-01 | True | True | False | False | Allow invoice download |
| TC-LOG-02 | False | True | False | False | Deny because account is inactive |
| TC-LOG-03 | True | False | True | False | Allow due to billing permission |
| TC-LOG-04 | True | False | False | False | Deny because user is neither owner nor has permission |
| TC-LOG-05 | True | True | False | True | Deny because account is locked |
| TC-LOG-06 | True | True | True | False | Allow; both permission conditions true still satisfies OR |

The cases above cover the key business branches. If MC/DC is needed for all four conditions, additional test pairs must be selected keeping the remaining conditions appropriately fixed to independently prove each condition. Do not conclude MC/DC merely from the table having both True and False values.

### What Should the Expected Result Verify?

When allowed:

- The user receives the exact invoice belonging to the authorized order.
- The returned file or data has the matching order identifier.
- Data from other orders is not returned.

When denied:

- The download action is blocked according to the contract.
- Invoice content is not returned.
- No successful download is recorded.
- Order status and invoice data are not modified.

If the system returns the same message for multiple denial reasons for security reasons, tests can still verify each condition by observing appropriate outcomes and internal data. Do not require public messages to disclose sensitive permissions or states if policy forbids it.

## 8. Combining Logical Conditions with Boundary Values

Boolean conditions are often formed from numeric, date, or string comparisons. In such cases, test both the combination logic and the values that cause the condition to transition from False to True.

For example, a promotion applies when:

~~~text
ELIGIBLE = subtotal >= 500000 AND memberLevel = GOLD
~~~

Two conditions:

- C1: subtotal is greater than or equal to 500,000 VND.
- C2: memberLevel equals GOLD.

Tests must check:

| Test ID | subtotal | memberLevel | C1 | C2 | Expected |
|---|---:|---|---|---|---|
| TC-BOUND-LOG-01 | 499,999 | GOLD | False | True | Not eligible |
| TC-BOUND-LOG-02 | 500,000 | GOLD | True | True | Eligible |
| TC-BOUND-LOG-03 | 500,001 | GOLD | True | True | Eligible |
| TC-BOUND-LOG-04 | 500,000 | SILVER | True | False | Not eligible |

The three values 499,999, 500,000, and 500,001 test immediately below, exactly at, and immediately above the threshold. The tests also verify the membership condition independently.

If the policy adds promo codes or product categories, the expression can become a compound decision. Use a truth table or decision table to test interactions while keeping boundary tests for each numeric condition.

## 9. Conditions with Missing, Null, or Unknown Values

In the basic Boolean model, each condition is only True or False. However, real data can be missing, null, or unknown.

Examples:

- Account status is unavailable.
- User permissions have not been loaded.
- Identity verification field has a null value.
- Database returns UNKNOWN when comparing against NULL.

Do not automatically treat these cases as False if the contract does not specify it. In SQL, comparisons with NULL usually yield UNKNOWN under three-valued logic, not TRUE or FALSE. Other languages and frameworks may handle null differently.

### Defining How Unknown Values Are Handled

For each condition that can be missing or unloaded, determine:

- Does the system wait for data?
- Deny following a fail-closed principle?
- Use a published default value?
- Return an incomplete-data error?
- Re-evaluate when data arrives?

For access permissions and sensitive actions, policy usually needs to clearly define how to fail safely when a condition cannot be verified. Nevertheless, the specific expected result must still be grounded in system requirements.

### Dedicated Tests for Unknown States

| Test ID | Condition | Value | Objective |
|---|---|---|---|
| TC-UNKNOWN-01 | accountActive | Missing | Verify handling when account status is unavailable |
| TC-UNKNOWN-02 | hasPermission | null/unloaded | Verify no unauthorized permission is granted |
| TC-UNKNOWN-03 | paymentStatus | Unknown | Verify payment is not inferred as paid |

If the system uses three-valued logic, model it separately and construct expected results for UNKNOWN. Do not force every value into Boolean before understanding the rule.

## 10. Short-Circuit Evaluation and Evaluation Order

Some languages use short-circuit evaluation:

- With AND, if the left-hand side is already False, the right-hand side may not be evaluated.
- With OR, if the left-hand side is already True, the right-hand side may not be evaluated.

Example:

~~~text
accountExists AND account.hasPermission
~~~

If accountExists is False, a short-circuiting language may skip accessing account.hasPermission.

### When Does Evaluation Order Matter?

- The right-hand side may throw an error if the left-hand side is not satisfied.
- The condition contains service calls, queries, or side effects.
- Requirements specify check order and error precedence.
- Performance depends on avoiding expensive condition evaluations.

### Considerations When Designing Tests

At the business testing level, focus on decision outcomes and observable effects. If evaluation order is a technical requirement, test it separately using logs, spies, mocks, or appropriate evidence.

Avoid placing actions with side effects inside a Boolean condition whenever possible. Relying on an expression not evaluating its right-hand side should not be the sole mechanism protecting data or permissions. Critical security and integrity checks must be enforced explicitly at appropriate boundaries.

## 11. Common Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Confusing condition with action | Expression and expected result are unclear | Separate condition, decision, and action |
| Using OR when business requires AND | Allows action when only one condition is true | Write a truth table and check every combination |
| Using AND when business requires OR | Rejects valid cases | Confirm whether "or" is inclusive or exclusive |
| Using XOR for "A or B" wording | Excludes cases where both A and B are true even when policy allows them | Only use XOR when requirements state "exactly one" |
| Missing parentheses | Expression is interpreted with unintended precedence | Write explicit parentheses |
| Incorrectly negating a group of conditions | Allow or deny condition gets inverted | Apply De Morgan's laws properly |
| Testing only the final decision | May miss an unevaluated condition | Add condition coverage or MC/DC based on risk |
| Testing only individual conditions | Misses combination defects | Verify decision coverage and important combinations |
| Treating null as false | Incorrect results when data is unknown | Model missing/null/unknown separately |
| Concluding MC/DC from condition coverage | Does not prove each condition independently changes the decision | Create test pairs holding other conditions constant |
| Ignoring boundary values inside conditions | Misses threshold bugs | Combine partitioning and boundary value analysis |

## 12. Templates for Documenting Conditions and Tests

### Decision Specification Template

| Field | Content |
|---|---|
| Decision ID | Decision identifier |
| Decided action | Allow, deny, or processing branch |
| Condition ID | Identifier for each atomic condition |
| Expression | Logical formula with parentheses |
| Data source | Field, state, or service providing the condition |
| Possible values | True/False or also Unknown if needed |
| Action when True | Outcome when decision is true |
| Action when False | Outcome when decision is false |
| Source requirement | Requirement ID and Rule ID |
| Risk | Consequence if decision is wrong |

### Test Case Template

~~~text
Test ID:
Title:
Decision ID:
Objective:
Requirement / Rule / Risk ID:

Expression:

Input conditions:
- C1:
- C2:
- C3:

Initial state:
Data:
Steps:
1.
2.

Expected result:
- Value of each condition:
- Decision outcome:
- System action:
- Post-operation state/data:
- Effects that must not occur:

Coverage level:
- Condition / Decision / Condition-Decision / MC/DC

Evidence:
~~~

### Coverage Matrix

| Decision ID | Condition ID | Test ID | Condition True | Condition False | Decision True | Decision False |
|---|---|---|---|---|---|---|
| DEC-DOWNLOAD-01 | C1: ACTIVE | TC-LOG-01, TC-LOG-02 | Yes | Yes | Yes | Yes |
| DEC-DOWNLOAD-01 | C2: OWNER | TC-LOG-01, TC-LOG-04 | Yes | Yes | Yes | Yes |
| DEC-DOWNLOAD-01 | C3: BILLING_PERMISSION | TC-LOG-03, TC-LOG-04 | Yes | Yes | Yes | Yes |
| DEC-DOWNLOAD-01 | C4: LOCKED | TC-LOG-01, TC-LOG-05 | Yes | Yes | Yes | Yes |

This matrix illustrates condition/decision coverage at the sample test suite level; to claim MC/DC, independent test pairs for each condition must be explicitly documented as shown in the previous section.

## 13. Choosing Coverage Levels by Risk

Not every decision requires the same coverage level. Choose the level based on the consequences of faulty logic, expression complexity, frequency of use, and industry requirements.

- **Low risk:** test true/false decision outcomes and primary conditions.
- **Medium risk:** condition/decision coverage, truth tables for important combinations, and boundary values.
- **High risk:** consider MC/DC, unknown-condition checks, failure combinations, operator precedence, and independent evidence.

For example, a UI label display condition may only need decision coverage. An authorization, money transfer, or approval decision may need deeper testing because an omitted condition could lead to unauthorized access or transactions.

High coverage does not replace requirement quality. If an expression is built from an incorrect or incomplete rule, tests may achieve 100% coverage of the expression while still verifying the wrong behavior. Always trace back to confirmed requirement sources.

## 14. Process for Designing Logic Decision Tests

1. **Identify the decision:** record the action or branch the system must choose.
2. **Separate conditions:** identify atomic conditions and data sources.
3. **Interpret wording:** clarify AND, inclusive OR, XOR, negation, and implication.
4. **Write the expression:** use parentheses to explicitly show grouping and order.
5. **Build a truth table:** verify expression logic across Boolean combinations.
6. **Define unknown states:** handle missing, null, or unloaded data if applicable.
7. **Select coverage level:** condition, decision, condition/decision, or MC/DC according to risk.
8. **Select data:** create representative and boundary values for numeric, date, or categorical conditions.
9. **Write test cases:** record preconditions, data, actions, expected results, and side effects.
10. **Trace and review:** link Condition ID, Decision ID, Requirement ID, and Risk ID; confirm there are no unapproved assumptions.

## 15. Pre-Completion Checklist

- [ ] The action being decided is clearly stated.
- [ ] Each atomic condition has a definition and data source.
- [ ] Simple conditions and compound decisions are distinguished.
- [ ] AND, OR, NOT, XOR, or implication are used with accurate meaning.
- [ ] Parentheses are used to clarify grouping and precedence.
- [ ] Words such as "and", "or", "only if", and "if" are clearly interpreted.
- [ ] Truth tables are reviewed for necessary combinations.
- [ ] Each condition is tested True and False according to the chosen coverage level.
- [ ] The overall decision produces both True and False outcomes.
- [ ] MC/DC is claimed only when each condition has test pairs proving independent effect.
- [ ] Boundary values of numeric/date conditions are tested.
- [ ] Missing, null, and unknown values are handled according to the contract.
- [ ] Expected results verify both actions and related data effects.
- [ ] Coverage level fits risk and applicable standards.
- [ ] Tests trace back to Decision ID, Condition ID, and source requirements.

## Conclusion

Simple conditions describe individual true/false factors; compound decisions combine them to choose an action or processing branch. Separating atomic conditions, using accurate operators and parentheses, building truth tables, and selecting an appropriate coverage level help detect logic defects systematically. When combining condition/decision coverage or MC/DC with boundary values, unknown data states, and requirement traceability, test cases can clearly demonstrate why the system must allow or deny an action.
