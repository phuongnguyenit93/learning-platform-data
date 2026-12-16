# MC/DC and Proving the Independent Effect of Each Condition

A business decision often depends on multiple conditions at the same time. For example, a system allows payment only when the account is active, the user is authenticated, and the order is still valid. Testing one case where all conditions are true only proves the happy path. Testing each condition once as true and once as false still does not necessarily prove that each condition genuinely alters the decision outcome.

**Modified Condition/Decision Coverage (MC/DC)** is a logic coverage criterion requiring proof that each component condition can independently change the overall decision outcome. Rather than merely counting how many times a condition takes `true` or `false`, MC/DC seeks test pairs that demonstrate each condition's individual impact on the decision.

Within `VALIDATION_TESTING_TEST_DESIGN`, MC/DC helps design test cases from multi-condition logical expressions, clarifies which condition determines the outcome, and provides evidence traceable to business rules. This lesson focuses on decomposing expressions, constructing independence pairs, distinguishing MC/DC variants, and handling constraints that make an independence pair hard or impossible to execute.

## 1. What Is MC/DC?

MC/DC stands for *Modified Condition/Decision Coverage*. This criterion requires:

1. Every relevant entry and exit point in the program is invoked according to the applicable coverage criterion.
2. Every decision takes both `true` and `false` outcomes.
3. Every component condition takes both `true` and `false` in the test suite.
4. For every condition, there is evidence that changing that condition alone changes the decision outcome, while the effects of remaining conditions are controlled according to the selected MC/DC variant.

A **decision** is the overall Boolean expression controlling a branch or result. A **condition** is a component Boolean expression that can affect that decision.

Example:

```text
decision = is_authenticated AND account_active AND order_valid
```

In this expression:

- `is_authenticated` is condition A.
- `account_active` is condition B.
- `order_valid` is condition C.
- The result of `A AND B AND C` is decision D.

To prove A independently affects D, we need a test pair where A changes, D changes, and B and C are held fixed according to the chosen criterion. The same applies for B and C.

MC/DC is commonly used in systems with high safety or reliability requirements, yet the technique is also valuable when an important business decision has multiple conditions and the team needs clear evidence for each condition.

## 2. Distinguishing Statement, Decision, Condition, and MC/DC Coverage

Coverage criteria answer different questions:

| Criterion | Question Answered | What Is Not Guaranteed |
|---|---|---|
| Statement coverage | Was the statement executed? | Whether all decision outcomes were tested |
| Decision/branch coverage | Did the decision yield both `true` and `false`? | Whether each component condition has an independent effect |
| Condition coverage | Did each component condition take `true` and `false`? | Whether changing each condition alone changes the decision |
| MC/DC | Does each condition have an independence-pair proving effect on the decision? | Does not automatically prove all paths or all combinations were tested |

Example with `A AND B`:

| Test | A | B | D = A AND B |
|---|---|---|---|
| T1 | True | True | True |
| T2 | False | False | False |

These two tests cover both outcomes of D and both values of A and B. However, they do not prove A or B individually changes D, because both conditions changed together. It is impossible to determine which condition caused the decision change.

An MC/DC-compliant test set for `A AND B` is:

| Test | A | B | D |
|---|---|---|---|
| T1 | True | True | True |
| T2 | False | True | False |
| T3 | True | False | False |

- A's independent effect: compare T1 with T2; B stays `True`, A changes and D changes.
- B's independent effect: compare T1 with T3; A stays `True`, B changes and D changes.

These three tests satisfy MC/DC for the simple expression `A AND B`. They also cover both decision outcomes and both values of each condition.

## 3. Decomposing Decisions into Atomic Conditions

Before creating tests, accurately identify the decision and component conditions. Each condition must be a Boolean expression that can be evaluated separately within the decision's logic.

Example:

```text
can_submit = user_authenticated
             AND account_active
             AND (is_owner OR is_admin)
             AND document_not_expired
```

We can name them:

- A = `user_authenticated`.
- B = `account_active`.
- C = `is_owner`.
- D = `is_admin`.
- E = `document_not_expired`.
- Decision D0 = `A AND B AND (C OR D) AND E`.

Do not treat `(C OR D)` as a single atomic condition if the goal is to prove the independent effects of `is_owner` and `is_admin`. Decompose down to the component conditions that requirements need to verify.

### Naming and Documenting Condition Definitions

Each condition should have:

- A stable ID, e.g., `COND-AUTH-01`.
- Source expression or attribute.
- Business meaning.
- Data source and value type.
- Rule converting values to `true`/`false`.
- Preconditions or dependencies.

Example:

| ID | Condition | Meaning | Evaluation Rule |
|---|---|---|---|
| A | `user_authenticated` | User is authenticated | `true` when session or token is valid |
| B | `account_active` | Account is allowed to operate | `true` when account status is `ACTIVE` |
| C | `is_owner` | User owns the document | `true` when user ID matches owner ID |
| D | `is_admin` | User has appropriate admin permission | `true` when admin permission is granted and active |
| E | `document_not_expired` | Document is still valid | `true` when check timestamp is within validity period |

Conditions must be defined according to real rules. For example, admin permission might not bypass a locked account state; if so, do not merge the permission condition with the active-account condition.

### Distinguishing Boolean Conditions from Input Data

A Boolean condition may be derived from multiple data values. For example, `account_active` can be derived from account status, expiration date, and lock flags. MC/DC examines Boolean conditions within the decision, while data tests may need to verify how that condition is computed.

If `account_active` is false because the account is locked or because the account is closed, those may be two distinct data partitions needing separate tests. Creating two MC/DC conditions is unnecessary if the decision expression only receives a single Boolean `account_active`, but ensure the logic producing that Boolean is tested at the appropriate level.

## 4. Principles for Creating Independence Pairs

For each condition Cᵢ, find two test cases such that:

1. The value of Cᵢ differs between the two tests.
2. The overall decision outcome differs.
3. The effects of other conditions are held constant or shown to be masked according to the MC/DC variant used.
4. Both tests stay within allowed data domains and states, unless the specific goal is testing rejection of invalid data.

Under *unique-cause MC/DC*, remaining conditions must hold identical values. Under *masking MC/DC*, certain other conditions can change if that change is masked and does not affect the decision outcome in the pair under test.

### Example with AND

Consider:

\[
D = A \land B \land C
\]

A simple test set:

| Test | A | B | C | D |
|---|---|---|---|---|
| T1 | T | T | T | T |
| T2 | F | T | T | F |
| T3 | T | F | T | F |
| T4 | T | T | F | F |

Independence pairs:

- A: T1/T2.
- B: T1/T3.
- C: T1/T4.

Each condition is individually toggled from `T` to `F` while the other two remain `T`. This four-test set satisfies unique-cause MC/DC for a three-condition AND expression.

### Example with OR

Consider:

\[
D = A \lor B \lor C
\]

A simple test set:

| Test | A | B | C | D |
|---|---|---|---|---|
| T1 | F | F | F | F |
| T2 | T | F | F | T |
| T3 | F | T | F | T |
| T4 | F | F | T | T |

Independence pairs:

- A: T1/T2.
- B: T1/T3.
- C: T1/T4.

Each condition is individually toggled from `F` to `T` while the other two remain `F`.

### Why Must the Decision Outcome Change?

If A changes while the decision remains unchanged, there is no evidence that A independently affects the decision in that pair. For example, in `A OR B`, when B is always `True`, changing A from `False` to `True` does not change D. B is masking A's effect in that context.

To prove A has an effect, set B=`False` so D reflects A's value. The pair `(A=False, B=False)` and `(A=True, B=False)` proves A's effect.

## 5. Complete Example: Expression with AND and OR

Consider the decision:

\[
D = (A \land B) \lor C
\]

There are three atomic conditions A, B, and C. The full truth table has eight combinations:

| A | B | C | A AND B | D |
|---|---|---|---|---|
| T | T | T | T | T |
| T | T | F | T | T |
| T | F | T | F | T |
| T | F | F | F | F |
| F | T | T | F | T |
| F | T | F | F | F |
| F | F | T | F | T |
| F | F | F | F | F |

A four-test set can prove the independent effect of all three conditions under unique-cause MC/DC:

| Test | A | B | C | D |
|---|---|---|---|---|
| T1 | T | T | F | T |
| T2 | F | T | F | F |
| T3 | T | F | F | F |
| T4 | F | T | T | T |

Proof pairs:

- **A independent:** T1 and T2. B=`T`, C=`F` held constant; A changes `T` to `F`; D changes `T` to `F`.
- **B independent:** T1 and T3. A=`T`, C=`F` held constant; B changes `T` to `F`; D changes `T` to `F`.
- **C independent:** T2 and T4. A=`F`, B=`T` held constant; C changes `F` to `T`; D changes `F` to `T`.

Thus, four tests cover the values of A, B, and C, both outcomes of D, and provide an independence pair for each condition. The full truth table remains useful to check expression correctness, though running all eight combinations is not always needed if the goal is MC/DC and no other constraints apply.

## 6. Unique-Cause MC/DC and Masking MC/DC

There are different ways to define independence in MC/DC. The team must agree on the applicable variant based on standards, contracts, or project processes. Never claim "MC/DC achieved" without stating how other conditions in the pairs were handled.

### Unique-Cause MC/DC

Under unique-cause MC/DC, when comparing two tests to prove condition Cᵢ:

- Cᵢ must change.
- The decision must change.
- All remaining conditions must hold identical values.

For example, with `D = A AND B`, the pair `(A=T, B=T)` and `(A=F, B=T)` proves A; the pair `(A=T, B=T)` and `(A=T, B=F)` proves B.

The advantage is clear, easily reviewable reasoning. The limitation is that pairs may be impossible to construct when conditions are constrained by data or when expressions have repeated and dependent conditions.

### Masking MC/DC

Under masking MC/DC, the condition under test must still change and the decision must change. Other conditions may change between the two tests if their changes are masked in the expression and do not invalidate the conclusion about the target condition's effect.

"Masked" means the other condition's change does not influence the decision outcome within the context of the pair under consideration. This must be proven from the Boolean structure, rather than merely asserting that the other condition is unimportant.

Masking MC/DC is useful when keeping all other conditions fixed is unconstructible or violates constraints, yet its application must adhere to the project standard's definition. Masking must never be used as an arbitrary excuse to let multiple conditions change without analysis.

### Which Variant to Choose?

Determine:

- Which standard or regulation requires MC/DC.
- Whether that standard accepts unique-cause, masking, or another specific rule.
- Which interpretation the coverage tool uses.
- Whether conditions have data relationships making unique-cause pairs infeasible.
- What evidence must be archived so reviewers can verify independence pairs.

If the project does not specify one, agree on the application approach before designing the test suite and document it in the test plan.

## 7. Masked Conditions vs. Outcome-Determining Conditions

In a Boolean expression, a condition can take both `true` and `false` while having no effect on the decision in certain contexts.

Example:

\[
D = A \lor B
\]

When B=`True`, D is always `True` regardless of A. Hence, B masks A's effect in any two tests where B=`True`. To prove A, set B=`False`.

Similarly, with:

\[
D = A \land B
\]

When B=`False`, D is always `False` regardless of A. B masks A's effect in that context. To prove A, set B=`True`.

### Context Selection Guide Table

| Expression | Condition to Prove | Value to Hold for Remaining Condition | Reason |
|---|---|---|---|
| `A AND B` | A | B=`True` | When B is false, D is always false |
| `A AND B` | B | A=`True` | When A is false, D is always false |
| `A OR B` | A | B=`False` | When B is true, D is always true |
| `A OR B` | B | A=`False` | When A is true, D is always true |

Selecting this context is the direct way to build unique-cause pairs for two-condition expressions. For complex expressions, analyze structure and optionally build truth tables or use Boolean analysis tools.

## 8. Data Constraints Can Make Independence Pairs Hard to Create

In real systems, conditions are not always independent in data. Example:

```text
D = is_minor OR has_guardian_consent
```

If data rules mandate that minors must always have a guardian in certain transaction types, it may not be possible to construct a valid business data combination for a specific independence pair. Distinguish business constraints from assumptions made by the test designer.

Handling steps:

1. Write the Boolean expression and define each condition.
2. Document data or state constraints with confirmed sources.
3. Find test pairs that change the condition under test and the decision outcome.
4. Check whether the pair lies within the valid domain.
5. If unique-cause is infeasible, determine whether masking MC/DC is accepted by the standard and can be proven.
6. If no valid pair exists under mandatory criteria, record the gap or exception requiring approval; do not self-declare MC/DC achieved.

### Do Not Create Contract-Violating Fake Data Just for Coverage

One can call an internal function directly with a combination that cannot appear via the API to exercise a technical branch. However, that test does not prove the system achieves MC/DC on the valid business domain if the criterion requires evaluating real flows.

Distinguish between:

- Tests within the supported input domain.
- Component tests with deliberate mocked states or data.
- Input validation tests for invalid data at public boundaries.
- Tests checking defensive code when invariants are violated.

Each category has its own objective and coverage scope. Label them accurately so reports do not mislead.

## 9. Repeated Conditions and Complex Expressions

A variable or condition can appear multiple times in the same decision:

```text
D = (A AND B) OR (A AND C)
```

In Boolean algebra, the expression simplifies to:

\[
D = A \land (B \lor C)
\]

If the same variable A appears twice, determine whether it is treated as one logical condition or two *condition occurrences* according to tool and standard definitions. If both occurrences are actually computed from the same value, they cannot be varied independently in input data. If each function call or data read can return different values, that is an expression stability issue and the value may need to be captured before evaluation.

For example, avoid expressions with side effects such as:

```python
if read_flag() and read_flag():
    perform_action()
```

Two reads may return different results if the source changes mid-evaluation. If the business intends to check the same flag, read it once into a variable and reuse that value. Expressions with pure, stable conditions make MC/DC analysis understandable and test results reproducible.

### Can Expressions Be Simplified?

Boolean simplification can expose redundant conditions or non-affecting branches, but you must not replace the measured expression with an equivalent one and claim coverage on the original code is achieved. MC/DC is measured on the specific decision structure per tool rules. If refactoring the expression, re-run coverage on the modified code and update traceability links.

## 10. Evaluating Conditions in Nested Expressions

A business decision can be written as multiple nested `if` statements or a single large Boolean expression. Example:

```python
def can_refund(order, user):
    if not user.authenticated:
        return False

    if not user.has_refund_permission:
        return False

    if order.status == "DELIVERED" and order.within_return_window:
        return True

    return False
```

This code contains multiple separate decisions:

- Decision 1: `user.authenticated`.
- Decision 2: `user.has_refund_permission`.
- Decision 3: `order.status == DELIVERED AND order.within_return_window`.

Do not merge all conditions of a function into a single decision if code structure and tools measure them as separate decisions. MC/DC is typically evaluated per decision; each decision needs its own set of independence pairs for its conditions.

If you want to verify the overall business rule as a single expression, model it separately in test design, while distinguishing business-model coverage from tool-measured MC/DC on executable code.

## 11. Short-Circuit Evaluation and Measuring MC/DC

Many languages evaluate Booleans using short-circuiting:

- With `A AND B`, if A=`False`, B may not be evaluated.
- With `A OR B`, if A=`True`, B may not be evaluated.

This can affect instrumentation and how tools report condition coverage or MC/DC. Distinguish between logical values determined by data and whether the sub-expression actually executed at that moment.

Example:

```python
if is_authenticated(user) and account_active(user):
    allow_access()
```

If `is_authenticated` returns `False`, `account_active` may not be called. That does not automatically mean the test lacks a logical value for B; however, some tools only record conditions that were evaluated and may require extra tests or specific instrumentation modes.

Best practices:

- Avoid conditions with side effects.
- Use deterministic and reproducible input values.
- Check how the tool measures short-circuited conditions.
- Read standard and tool documentation to see how MC/DC pairs are calculated.
- Do not infer coverage is met solely from a Boolean truth table if instrumentation reports otherwise.

## 12. Designing Test Cases from MC/DC Pairs

An MC/DC pair serves as evidence for one condition within one decision. When translating into test cases, bind Boolean values to concrete data, preconditions, and observable results.

Example refund-authorization decision:

\[
D = authenticated \land permission \land (delivered \land withinWindow)
\]

Let:

- A = user is authenticated.
- B = user has refund permission.
- C = order is delivered.
- D = still within return/refund window.
- Overall decision R = `A AND B AND C AND D`.

A simple test set uses an all-true baseline and toggles each condition false one by one:

| Test | A | B | C | D | R |
|---|---|---|---|---|---|
| REF-01 | T | T | T | T | T |
| REF-02 | F | T | T | T | F |
| REF-03 | T | F | T | T | F |
| REF-04 | T | T | F | T | F |
| REF-05 | T | T | T | F | F |

Independence pairs are REF-01/REF-02 for A, REF-01/REF-03 for B, REF-01/REF-04 for C, and REF-01/REF-05 for D.

### Mapping to Executable Data

| Test | Data / Preconditions | Action | Expected Result |
|---|---|---|---|
| REF-01 | Logged-in user with permission; order delivered and within window | Submit refund request | Allow proceeding with refund flow |
| REF-02 | Unauthenticated user; remaining conditions met | Submit same request | Reject authentication; do not create refund |
| REF-03 | Authenticated user without permission; order delivered and within window | Submit request | Reject permission; do not create refund |
| REF-04 | Valid user; order not yet delivered; remaining conditions met | Submit request | Reject by order status |
| REF-05 | Valid user; order delivered but past window | Submit request | Reject by expiration window |

Tests hold other factors stable to prove each condition has an individual effect. If real business rules allow exceptions—such as an admin refunding past the window—update the expression and test model according to the approved rule.

### Expected Results Are Not Just Boolean

For business tests, beyond the decision outcome, you may need to verify:

- Appropriate response code or message.
- Order and transaction states remain unchanged when rejected.
- No unintended refund transaction is created.
- Audit log records actor and reason if rules require it.
- When allowed, the refund workflow is initiated exactly once.

MC/DC proves the logical effect of conditions. It does not automatically guarantee all downstream business effects after the decision are right; additional oracles and assertions are needed.

## 13. Test Count and Minimizing Combinations

For a decision with N conditions, full combinations can reach (2^N). MC/DC usually allows fewer tests than full truth-table coverage.

For simple AND or OR expressions with N independent conditions, one baseline plus N tests toggling each condition yields N+1 tests total. This is an easy structure to apply, though not a guaranteed minimum formula for every complex or constrained expression.

For expressions with nested AND/OR, negations, repeated conditions, or data constraints, required test counts depend on Boolean structure and MC/DC variant. More than N+1 tests may be needed.

### Do Not Optimize Test Count Before Proving Pairs

A small test set is valuable only when every condition has a valid independence pair. Do not delete a test simply because it looks similar to another; a single test can participate in multiple different proof pairs.

Optimization process:

1. Create independence pairs for each condition.
2. Merge identical tests across pairs.
3. Re-verify every pair after optimization.
4. Cross-check tool coverage reports.
5. Add tests for constraints, boundaries, or risks not covered by MC/DC.

## 14. Conditions That Cannot Prove Independent Effect

Sometimes a condition cannot alter the decision within the allowed data domain. Possible causes:

- The condition is masked by another condition in all valid combinations.
- Two conditions are logically dependent or always share the same value.
- Data constraints eliminate all required combinations.
- Redundant condition due to a faulty expression or simplified logic.
- Incorrect business model or improper condition decomposition.

Do not immediately mark that condition as "not applicable". Check:

1. Is the condition truly an independent condition in the requirements?
2. Could the expression be miscoded or contain a redundant condition?
3. Does the constraint have a confirmed source, or is it merely a test assumption?
4. Is there another call path, configuration, or state enabling an independence pair?
5. Does the standard permit masking MC/DC in this case?
6. Should code be fixed, the model corrected, or an exception approval requested?

If a condition cannot independently affect the outcome because it is completely masked by other logic, it may not need to exist in the expression. However, deciding to remove or merge a condition must rest on requirements and impact analysis, not just chasing coverage.

## 15. Checking Logical Expressions with Tools

Tools can help generate truth tables, find MC/DC pairs, and measure coverage on code.

### Truth Tables

For small condition counts, truth tables reveal all combinations and candidate pairs. With N Boolean conditions, the full table has (2^N) rows. When N is large, Boolean analysis tools or solvers can be used.

### MC/DC Coverage Tools

Some tools measure MC/DC via executable code instrumentation. They can report:

- Uncovered decisions and conditions.
- Tests contributing to each independence pair.
- Short-circuited or masked conditions.
- Branches or pairs unprovable under configuration.
- Detailed reports by file, function, and line.

Confirm how the tool interprets MC/DC, especially with repeated conditions, short-circuiting, or masking. Two tools may use similar terminology while recording pairs differently.

### SAT/SMT and Boolean Solvers

Solvers can find values for two tests such that the target condition flips, the decision flips, and other conditions satisfy the variant's constraints. If no pair is found, the result must be interpreted within the entered model and constraints.

Solvers do not validate that business requirements are correct. Designers must still check whether the expression, data domains, and constraints reflect the real product.

### Independent Manual Review

For critical decisions, have someone else review:

- List of atomic conditions.
- Truth table or equivalent expression.
- Test pairs proving each condition.
- Corresponding concrete data.
- Coverage tool outputs.

Independent review catches cases where a test pair alters multiple conditions or execution data does not match intended Boolean values.

## 16. Traceability from Requirements to MC/DC Pairs

Each decision should link to a requirement or business rule. Each condition needs a definition and test pairs proving its effect. This helps teams understand why conditions exist and which tests to update when rules change.

Example traceability structure:

| Level | Identifier | Content |
|---|---|---|
| Requirement | `REFUND-RULE-01` | Only valid authorized users may request refunds within the window |
| Decision | `DEC-REFUND-01` | Decision expression allowing refunds |
| Condition | `COND-AUTH`, `COND-PERM`, `COND-DELIVERED`, `COND-WINDOW` | Component conditions |
| MC/DC pair | `PAIR-AUTH-01`, `PAIR-PERM-01`, ... | Pairs proving each condition's effect |
| Test case | `REF-01` to `REF-05` | Executable data and actions |
| Evidence | Coverage report, response, states | Outcome evidence |

### MC/DC Pair Documentation Template

| Field | Information to Record |
|---|---|
| Decision ID | Decision identifier and Boolean expression |
| Condition ID | Condition being proven |
| MC/DC variant | Unique-cause or masking per applicable criterion |
| Test A / Test B | Two test cases forming the pair |
| Condition values | Boolean values of all conditions in each test |
| Decision result | Decision outcome in both tests |
| Fixed/masked conditions | Explanation of how remaining conditions are controlled |
| Data mapping | Actual data producing the Boolean values |
| Constraint check | Confirmation that both tests are valid in scope |
| Evidence | Coverage or instrumentation report |

### MC/DC Test Case Template

| Field | Content |
|---|---|
| Test ID | Unique test case identifier |
| Requirement/Decision ID | Requirement and decision being tested |
| Condition values | Boolean value of each condition |
| Preconditions | Baseline state and data |
| Input/action | Concrete data and action |
| Expected decision | `true` or `false` |
| Expected behavior | Response, state, and business effects |
| Pair mapping | MC/DC pairs in which the test participates |
| Evidence | Results, logs, and coverage reports |

## 17. Common Mistakes

- **Confusing condition coverage with MC/DC.** Each condition taking both true/false does not prove independent effect.
- **Covering only both decision outcomes.** Decision coverage is insufficient to prove each condition.
- **Changing multiple conditions in a unique-cause pair.** Impossible to tell which condition changed the decision.
- **Choosing remaining condition values that mask the decision.** The pair fails to prove the target condition's effect.
- **Failing to decompose expressions to atomic conditions.** Can miss a condition inside AND/OR.
- **Not stating the MC/DC variant.** Reviewers do not know if other conditions were held fixed or masked.
- **Using invalid data to create pairs.** Can achieve an artificial Boolean pair that does not represent the supported domain.
- **Ignoring constraints between conditions.** A logical pair may be unconstructible from valid business data.
- **Confusing nested decisions with a single decision.** Coverage computed on code structure may differ from an aggregated model.
- **Ignoring short-circuiting.** Tool reports may not record unevaluated conditions as the designer expected.
- **Reusing SUT logic in the oracle.** Both can share the exact same defect.
- **Optimizing test count too early.** May delete a test needed for an independence pair.
- **Assuming MC/DC proves all paths.** MC/DC is not equivalent to path coverage or exhaustive combination testing.
- **Not archiving pairs and evidence.** Difficult to prove each condition had an independent effect.

## 18. MC/DC Test Design Process

1. **Identify requirements and decisions.** Choose the Boolean expression controlling the behavior to test.
2. **Decompose atomic conditions.** Assign IDs, definitions, and data sources to each condition.
3. **Identify decision structure.** Separate distinct decisions, nested conditions, and repeated conditions.
4. **Select MC/DC variant.** Determine unique-cause or masking per project standards and tools.
5. **Build truth table or Boolean model.** Compute decision outcomes for needed combinations.
6. **Find independence pairs for each condition.** Target condition changes, decision changes, and other conditions are controlled per criterion.
7. **Verify constraints.** Confirm pairs can be created from supported data domains, states, and configurations.
8. **Map to test data.** Translate Boolean values into concrete accounts, permissions, states, timestamps, or payloads.
9. **Write expected results.** Record decision outcome, responses, and business effects.
10. **Execute and measure coverage.** Use instrumentation or project-accepted tools.
11. **Review pairs and gaps.** Verify each condition has a pair and no artificial pairs exist.
12. **Archive traceability.** Link requirements, decisions, conditions, test pairs, results, and reports.

### Checklist Before Accepting MC/DC

- Decisions and Boolean expressions are clearly defined.
- All atomic conditions have IDs and business meanings.
- The MC/DC variant is explicitly stated.
- Each condition has at least one valid test pair.
- Target condition changes between the two tests.
- Decision outcome changes between the two tests.
- Remaining conditions are held constant or proven masked per criterion.
- Test pairs respect confirmed input domains and constraints.
- Short-circuiting and tool instrumentation behavior are accounted for.
- Expected results verify both decisions and necessary business effects.
- Coverage reports support conclusions and are archived with code version/configuration.
- Any infeasible pairs or exceptions have evidence and approval.

MC/DC does not merely require each condition to appear at both values. It requires evidence showing each condition can independently change the decision. When decisions are decomposed properly, test pairs are chosen under consistent criteria, and execution data reflects valid domains, teams can clearly prove each condition's effect, control logical coverage, and trace outcomes back to business rules.
