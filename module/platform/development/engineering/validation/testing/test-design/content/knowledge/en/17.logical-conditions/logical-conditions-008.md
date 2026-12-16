# Designing Tests for Nested Expressions and Negated Conditions

In **VALIDATION_TESTING_TEST_DESIGN**, business decisions are often written using multi-layered Boolean conditions. An action may be permitted only when the account is active, the user has appropriate permissions, the document is within the right scope, and no blocking state exists. When expressions contain multiple nested ANDs, ORs, and NOTs, reading wording alone or testing just a few true/false cases may not catch misplaced parentheses, incorrectly negated groups, or an omitted condition.

Designing tests for nested expressions requires clarifying logical structure before choosing data. Designers separate atomic conditions, group them with parentheses, determine the exact scope of each negation, build intermediate truth tables, and select combinations proving each condition affects the decision. This approach is especially critical for authorization rules, approvals, payment eligibility, business limits, and decisions with denial branches.

After this lesson, learners can:

- Analyze expressions with multiple layers of AND, OR, and NOT.
- Determine the exact scope of a negated condition.
- Use parentheses and intermediate truth tables to avoid misinterpreting expressions.
- Apply De Morgan's laws and Boolean transformations to verify equivalence.
- Translate business wording into reviewable nested expressions.
- Design tests for individual conditions, condition groups, and final decisions.
- Choose condition/decision coverage or MC/DC appropriate to risk.
- Handle missing, null, or unknown values according to contract.

## 1. Why Do Nested Expressions Need Dedicated Testing?

A simple expression like `A AND B` has two conditions. When nested groups are added, such as `A AND (B OR (C AND NOT D))`, readers must track multiple levels:

- A must be true.
- The innermost group `C AND NOT D` must be true for that branch to pass.
- The group `B OR (...)` only needs one branch to be true.
- The entire result must still satisfy A.

Common defects lie not in an individual comparison, but in how conditions combine:

- Missing parentheses causing operators to group wrongly.
- NOT negating only one condition when requirements meant negating the whole group.
- OR used instead of AND or vice versa.
- Conditions duplicated, omitted, or applied to the wrong scope.
- Null values treated as false even when the contract specifies dedicated handling.

### Atomic Conditions, Groups, and Decisions

Distinguish three levels:

| Level | Meaning | Example |
|---|---|---|
| Atomic condition | Smallest check yielding a logical value | `accountActive` |
| Condition group | A sub-expression grouped with parentheses | `isOwner OR hasDelegatedPermission` |
| Decision | Final Boolean result controlling an action | `CAN_VIEW_INVOICE` |

When reviewing tests, you need to know which condition, group, and final outcome each test checks. Recording only "valid permission" makes it impossible to know which OR branch or negated condition was tested.

## 2. Reading Nested Expression Structure

Consider the expression:

~~~text
Z = A AND (B OR (C AND NOT D))
~~~

The expression has three levels:

1. Innermost level: `C AND NOT D`.
2. Middle level: `B OR` result of the inner level.
3. Outer level: `A AND` result of the middle level.

Do not evaluate the outer level before clearly understanding the inner groups.

### Drawing an Expression Tree

The expression can be decomposed into a tree:

~~~text
                 AND
                /   \
               A     OR
                    /  \
                   B    AND
                       /   \
                      C    NOT
                             |
                             D
~~~

The tree shows `NOT` applies only to `D`, not to `C AND D` or the entire `OR` group.

### Computing Results Layer by Layer

Create intermediate columns:

~~~text
N = NOT D
G = C AND N
H = B OR G
Z = A AND H
~~~

Example with A = True, B = False, C = True, D = False:

- N = NOT False = True.
- G = True AND True = True.
- H = False OR True = True.
- Z = True AND True = True.

Recording intermediate results helps pinpoint which layer caused a mismatch if the actual result differs from expected.

### Parentheses Are Part of the Specification

The following two expressions are not equivalent:

~~~text
A AND (B OR C)
(A AND B) OR C
~~~

With A = False, B = False, C = True:

- A AND (B OR C) = False.
- (A AND B) OR C = True.

If test authors omit parentheses, tests may verify a different rule than the requirement. Therefore, preserve grouping structure from source documents or rewrite with explicit parentheses before implementing tests.

## 3. Single Negation vs. Group Negation

NOT can apply to an atomic condition or a sub-expression. The scope of NOT must be identified precisely.

### Negating One Condition

~~~text
NOT accountLocked
~~~

Means the account is not locked. This is the negation of a single condition.

### Negating an Entire Group

~~~text
NOT (accountLocked OR userSuspended)
~~~

Means simultaneously not locked and not suspended. Writing only:

~~~text
NOT accountLocked OR userSuspended
~~~

means "not locked or suspended", which is completely different from the original intent.

### Distinguishing "NOT A OR B" from "NOT (A OR B)"

| Expression | Interpretation |
|---|---|
| NOT A OR B | A is false or B is true |
| NOT (A OR B) | A is false and B is false |
| NOT A AND B | A is false and B is true |
| NOT (A AND B) | At least one of A or B is false |

In business requirements, phrases such as "not A or B", "without A and B", or "neither A nor B" can cause ambiguity. Convert them into parenthesized expressions and confirm with the requirement owner before establishing expected results.

### Negating Comparisons

Negating a comparison can be converted into the opposite comparison:

| Condition | Equivalent Negation |
|---|---|
| x > 10 | x <= 10 |
| x >= 10 | x < 10 |
| x < 10 | x >= 10 |
| x <= 10 | x > 10 |
| status = ACTIVE | status != ACTIVE, if value domain is defined |
| value IN {A, B} | value NOT IN {A, B}, if null values are handled separately |

For numbers and dates, preserve equality at the boundary accurately. For instance, `NOT(x >= 10)` is `x < 10`, not `x <= 10`.

Do not apply transformations to nullable data without checking language or database engine semantics. In SQL, comparisons with NULL can yield UNKNOWN rather than TRUE/FALSE.

## 4. Using De Morgan's Laws to Verify Negations

De Morgan's laws help transform the negation of a condition group:

~~~text
NOT (A AND B) = NOT A OR NOT B
NOT (A OR B) = NOT A AND NOT B
~~~

With three conditions:

~~~text
NOT (A AND B AND C)
    = NOT A OR NOT B OR NOT C

NOT (A OR B OR C)
    = NOT A AND NOT B AND NOT C
~~~

### Example: Negating a Permission Group

Requirement:

"Deny if the user is neither the owner nor has delegated permission."

Allow condition:

~~~text
CAN_ACCESS = isOwner OR hasDelegatedPermission
~~~

Equivalent deny condition:

~~~text
DENY = NOT (isOwner OR hasDelegatedPermission)
     = NOT isOwner AND NOT hasDelegatedPermission
~~~

If written incorrectly as:

~~~text
NOT isOwner OR NOT hasDelegatedPermission
~~~

then a user lacking just one of the two permissions is denied, even when they possess the other permission. This is a common logic defect when negating OR expressions.

### Verifying Equivalence with a Truth Table

| A | B | NOT(A OR B) | NOT A AND NOT B |
|---|---|---|---|
| False | False | True | True |
| False | True | False | False |
| True | False | False | False |
| True | True | False | False |

The last two columns match across all combinations, proving the two expressions are equivalent in two-valued Boolean logic.

### Using Transformations to Review Implementation

If requirements state `NOT(A OR B)` but code implements `NOT A OR NOT B`, the truth table shows the implementation is non-equivalent. Tests should pick `A = True, B = False` or `A = False, B = True` to expose the discrepancy.

You do not need tests for every algebraic transformation if there is no risk. Focus on expressions impacting permissions, money, state, or irreversible actions.

## 5. Translating Business Wording into Nested Expressions

Consider the requirement:

"A user can view an invoice if the account is active, the account is not locked, and the user is the order owner or has billing permission for the invoice's legal entity."

### Separating Atomic Conditions

| ID | Condition | Determination Method |
|---|---|---|
| C1 | Account is active | `accountStatus = ACTIVE` |
| C2 | Account is locked | `accountLocked = true` |
| C3 | User is order owner | `userId = order.ownerId` |
| C4 | Has billing permission | `hasBillingPermission = true` |
| C5 | Invoice belongs to authorized legal entity | `invoice.legalEntityId = user.authorizedLegalEntityId` |

### Writing the Expression

~~~text
CAN_VIEW_INVOICE =
    C1
    AND NOT C2
    AND (C3 OR (C4 AND C5))
~~~

Interpretation:

- The account must be active.
- The account must not be locked.
- The user can view if they are the order owner; if not the owner, they must have billing permission and the invoice must belong to the authorized legal entity.

Parentheses make clear that billing permission must go together with the legal entity condition. You cannot ignore C5 simply because C4 is true.

### Checking Branches

- Order owner, active account, and not locked: allow.
- Not order owner, has billing permission, and matching legal entity: allow.
- Not order owner, has billing permission, but wrong legal entity: deny.
- Not order owner and lacks billing permission: deny.
- Inactive account: deny regardless of permissions.
- Locked account: deny regardless of permissions.

These branches help establish an initial test suite before applying finer coverage criteria.

## 6. Layer-by-Layer Truth Table

For nested expressions, truth tables should include intermediate columns for sub-groups. This prevents calculation errors and helps explain expected results.

Consider:

~~~text
Z = A AND (B OR (C AND NOT D))
~~~

Let:

~~~text
N = NOT D
G = C AND N
H = B OR G
Z = A AND H
~~~

Full table:

| A | B | C | D | N = NOT D | G = C AND N | H = B OR G | Z |
|---|---|---|---|---|---|---|---|
| False | False | False | False | True | False | False | False |
| False | False | False | True | False | False | False | False |
| False | False | True | False | True | True | True | False |
| False | False | True | True | False | False | False | False |
| False | True | False | False | True | False | True | False |
| False | True | False | True | False | False | True | False |
| False | True | True | False | True | True | True | False |
| False | True | True | True | False | False | True | False |
| True | False | False | False | True | False | False | False |
| True | False | False | True | False | False | False | False |
| True | False | True | False | True | True | True | True |
| True | False | True | True | False | False | False | False |
| True | True | False | False | True | False | True | True |
| True | True | False | True | False | False | True | True |
| True | True | True | False | True | True | True | True |
| True | True | True | True | False | False | True | True |

There are four Boolean conditions, so the table has \(2^4 = 16\) combinations. Decision Z is true only when A is true and at least one of the two branches `B` or `(C AND NOT D)` is true.

### How to Use the Table During Review

1. Check column `NOT D`: values must invert `D`.
2. Check column `G`: true only when `C` is true and `D` is false.
3. Check column `H`: true if `B` is true or `G` is true.
4. Check `Z`: true only if both `A` and `H` are true.

If an intermediate column is wrong, you can pinpoint the exact expression layer needing review. Do not compare only the final result because two intermediate errors can sometimes cancel each other out in certain combinations.

## 7. Selecting Tests for Nested Expressions

Running the entire truth table is not always necessary. Coverage depth depends on complexity and the consequences of logic bugs.

### Condition Coverage

Each atomic condition must take both True and False at least once. This level catches conditions that are hardcoded or untested.

### Decision Coverage

The final decision needs at least one True outcome and one False outcome. This level verifies both allow and deny branches.

### Condition/Decision Coverage

Combines both requirements: each condition receives both values and the final decision produces both True and False. However, this level does not necessarily prove each condition independently changes the decision.

### MC/DC for Nested Expressions

Modified Condition/Decision Coverage (MC/DC) requires proving each atomic condition can independently change the decision while other conditions are appropriately held constant.

Consider the expression:

~~~text
Z = A AND NOT E AND (B OR (C AND D))
~~~

Where:

- A: account is active.
- E: account is locked.
- B: user is invoice owner.
- C: user has billing permission.
- D: invoice belongs to authorized legal entity.

The following test set proves the independent effect of all five conditions:

| Test | A | E | B | C | D | Z |
|---|---|---|---|---|---|---|
| T1 | True | False | True | False | False | True |
| T2 | False | False | True | False | False | False |
| T3 | True | True | True | False | False | False |
| T4 | True | False | False | False | False | False |
| T5 | True | False | False | False | True | False |
| T6 | True | False | False | True | True | True |
| T7 | True | False | False | True | False | False |

Proof pairs:

- A: T1/T2; only A changes and Z changes.
- E: T1/T3; only E changes and Z changes.
- B: T1/T4; only B changes and Z changes.
- C: T5/T6; only C changes and Z changes.
- D: T6/T7; only D changes and Z changes.

These seven tests also give Z both True and False, while each condition takes both values. Pairs are chosen to isolate each condition's effect in this specific expression; for other expressions, test counts and proof pairs may differ.

### When Is a Full Truth Table Needed?

Use a full table when condition counts are small, logic carries high risk, or independent review of all combinations is needed. With many conditions, use MC/DC, decision tables, or risk analysis to select tests. Do not reduce combinations based solely on count if a branch has severe consequences.

## 8. Designing Tests for Negations and Boundary Conditions

Negated conditions often contain comparisons or states. Tests must verify both values making the condition true and values making it false, especially at boundaries.

### Example Negated Threshold

Rule:

~~~text
ALLOW = accountActive AND NOT (failedAttempts >= 5)
~~~

Equivalent negation:

~~~text
ALLOW = accountActive AND failedAttempts < 5
~~~

Assuming `accountActive` is true:

| failedAttempts | failedAttempts >= 5 | NOT(...) | Expected |
|---:|---|---|---|
| 4 | False | True | Allow |
| 5 | True | False | Deny |
| 6 | True | False | Deny |

Exactly at boundary `5`, access must be denied. Mistakenly coding `failedAttempts <= 5` produces the wrong result at `5`.

### Negating a State Group

Suppose an account is disallowed from trading if it is locked or suspended:

~~~text
CAN_TRADE = accountActive AND NOT (locked OR suspended)
~~~

Equivalent to:

~~~text
CAN_TRADE = accountActive AND NOT locked AND NOT suspended
~~~

Required cases:

- Not locked, not suspended: state branch allows.
- Locked, not suspended: deny.
- Not locked, suspended: deny.
- Both locked and suspended: deny.

Testing the case where both are true verifies the system did not accidentally use XOR or check only one flag.

### Out-of-Domain Values and Nulls

If a condition is `status NOT IN {LOCKED, SUSPENDED}`, clarify how null or missing `status` is handled. Never assume null is a non-listed status and therefore permitted to trade. For sensitive permissions and states, requirements usually need to specify behavior clearly when verification is impossible.

## 9. Checking Equivalent Expressions and Simplification

An expression can be written in multiple equivalent forms. Transformations help during review, but should be used only if they preserve meaning within the defined data domain and Boolean semantics.

### Commonly Used Laws

| Law | Equivalent Form |
|---|---|
| Identity | A AND TRUE = A; A OR FALSE = A |
| Domination | A AND FALSE = FALSE; A OR TRUE = TRUE |
| Idempotent | A AND A = A; A OR A = A |
| Double negation | NOT(NOT A) = A |
| Commutative | A AND B = B AND A; A OR B = B OR A |
| Associative | (A AND B) AND C = A AND (B AND C) |
| Distributive | A AND (B OR C) = (A AND B) OR (A AND C) |
| De Morgan | NOT(A AND B) = NOT A OR NOT B |

### Do Not Simplify If It Harms Readability or Traceability

A shorter expression is not necessarily easier to review. For example:

~~~text
NOT (locked OR suspended)
~~~

and:

~~~text
NOT locked AND NOT suspended
~~~

may be equivalent in two-valued Boolean logic. The first directly reflects the policy "not in any blocking state"; the second may be convenient when testing individual conditions. Both the source expression and the normalized implementation expression can be kept in technical documentation.

### Beware of Null and Unknown Values

Some environments use three-valued logic or special null rules. Boolean laws do not always apply unmodified to null, UNKNOWN, or error values. Before simplifying:

- Identify the value domain of each condition.
- Determine how null and missing values map to conditions.
- Verify transformations under exact system semantics.
- Add tests for unknown values if they can occur.

Do not use algebraic simplification to hide cases where data has not been verified.

## 10. Short-Circuiting and Side Effects

Some languages evaluate expressions using short-circuiting:

- `A AND B` may skip evaluating `B` if `A` is already false.
- `A OR B` may skip evaluating `B` if `A` is already true.

With the expression:

~~~text
accountExists AND account.hasPermission
~~~

if `accountExists` is false, accessing `account.hasPermission` may not execute. This can avoid errors from accessing non-existent data.

### When Must Evaluation Order Be Tested?

- Later conditions can raise errors if earlier conditions are not true.
- Conditions invoke services or query data.
- Check ordering is part of the contract or a performance requirement.
- The system must return a denial reason following a priority order.

### Separate Decisions from Side Effects

Do not let a Boolean condition directly perform business actions such as charging money, writing data, or sending notifications. Conditions should evaluate true/false; actions should execute explicitly after the decision is evaluated.

If evaluation order is an implementation detail with no contract impact, do not force business tests to depend on internal ordering. Verify observable outcomes and effects.

## 11. Test Case Template for Nested Expressions

~~~text
Test ID:
Title:
Decision ID:
Objective:
Requirement ID / Rule ID / Risk ID:

Source expression:

Atomic conditions:
- C1:
- C2:
- C3:
- C4:

Expression groups:
- G1:
- G2:

Preconditions:
Input data:
Steps:
1.
2.

Condition values:
- C1:
- C2:
- C3:
- C4:

Intermediate results:
- G1:
- G2:

Expected result:
- Final decision:
- System action:
- State/data:
- Effects that must not occur:

Coverage level:
- Condition / Decision / Condition-Decision / MC/DC

Evidence:
~~~

### Traceability Matrix for Expressions

| Decision ID | Condition ID | Group | Test ID | Coverage Objective |
|---|---|---|---|---|
| DEC-INVOICE-01 | C1: accountActive | Outer condition | T1, T2 | C1 independently changes decision |
| DEC-INVOICE-01 | C2: accountLocked | Outer negation | T1, T3 | Lock negation is tested |
| DEC-INVOICE-01 | C3: isOwner | OR branch | T1, T4 | Owner branch |
| DEC-INVOICE-01 | C4: billingPermission | Nested AND branch | T5, T6 | Billing permission |
| DEC-INVOICE-01 | C5: legalEntityMatch | Nested AND branch | T6, T7 | Legal entity scope |

Test names in the matrix must match the actual test suite for the decision under test. When the expression changes, re-review all MC/DC pairs and tests covering condition groups.

## 12. Common Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Omitting parentheses in multi-level expressions | Condition grouping is misinterpreted | Write explicit parentheses and expression trees |
| Applying NOT to the wrong scope | Allow/deny conditions get inverted | Clearly distinguish single NOT vs. group NOT |
| Misapplying De Morgan's laws | AND/OR flipped inaccurately | Build truth tables for original and transformed expressions |
| Negating comparison operators wrongly | Bugs right at boundary values | Use operator comparison tables and test near boundaries |
| Checking only the final outcome | Cannot tell which sub-group failed | Record intermediate columns during review |
| Treating OR as XOR | Rejects cases where both conditions are true | Confirm inclusive vs. exclusive OR |
| Treating null as false | May allow or deny wrongly | Model UNKNOWN separately per contract |
| Testing only condition coverage | Does not prove conditions independently affect decision | Add decision coverage or MC/DC by risk |
| Claiming MC/DC without independence pairs | Coverage level reported inaccurately | List test pairs proving each condition |
| Simplifying expressions without checking null | Implementation deviates from source semantics | Check value domains and semantics before transforming |
| Letting conditions contain side effects | Results depend on evaluation order | Separate predicates from actions |

## 13. Process for Designing Tests for Nested Expressions and Negations

1. **Lock down business wording:** clarify "and", "or", "not", "only if", "at least one", and "exactly one".
2. **Separate atomic conditions:** assign IDs and identify data sources for each condition.
3. **Write parenthesized expressions:** explicitly indicate the scope of every AND, OR, and NOT.
4. **Draw an expression tree:** use when there are multiple nesting levels or multiple negations.
5. **Compute intermediate columns:** evaluate each group from inside out.
6. **Build a truth table:** use full tables when condition counts are small or risk is high.
7. **Transform and review:** apply De Morgan's laws or Boolean rules to check equivalence without changing meaning.
8. **Choose coverage level:** condition, decision, condition/decision, or MC/DC based on risk.
9. **Add boundary and unknown data:** check thresholds, missing, null, and unloaded states.
10. **Write expected results and trace:** record outcomes for each condition, group, decision, and action.

## 14. Pre-Completion Checklist

- [ ] Final decision and action under test are clear.
- [ ] Each atomic condition has an ID, definition, and data source.
- [ ] Expressions are written with explicit parentheses.
- [ ] Scope of each NOT is determined accurately.
- [ ] AND, OR, XOR, and implication are used with accurate business meaning.
- [ ] Sub-groups can be calculated and verified independently.
- [ ] De Morgan's laws are applied accurately if negation transformations occur.
- [ ] Negated comparisons preserve exact equality at boundaries.
- [ ] Truth tables or intermediate columns are reviewed.
- [ ] Each condition is tested True and False per the chosen coverage level.
- [ ] Final decision produces both True and False outcomes.
- [ ] MC/DC has test pairs proving independent effect for every condition.
- [ ] Boundary values of numeric/date conditions are tested.
- [ ] Missing, null, and UNKNOWN values are handled per contract.
- [ ] Expected results include actions and related data effects.
- [ ] Tests link to Decision ID, Condition ID, Requirement ID, and Risk ID.

## Conclusion

Nested expressions must be analyzed layer by layer to pinpoint the exact scope of AND, OR, and NOT. Parentheses, expression trees, intermediate truth tables, and De Morgan's laws clarify meaning and detect negation or grouping defects. By selecting tests via condition/decision coverage or MC/DC, combined with boundary values and unknown-data handling, teams can prove each condition accurately affects the final decision while preserving traceability to requirements.
