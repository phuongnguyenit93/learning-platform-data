# Multiple Condition Coverage and Combinatorial Growth by Conditions

## Objectives

A business decision or program condition is often built from multiple sub-conditions combined using `AND`, `OR`, `NOT`, or parentheses. Testing once for a true outcome and once for a false outcome does not necessarily verify how each sub-condition interacts. As the number of conditions increases, the number of value combinations can grow rapidly; without choosing an appropriate coverage criterion, a team can easily miss important branches or create an oversized test suite that is hard to run and maintain.

Multiple Condition Coverage (MCC) requires testing every combination of values of the sub-conditions in a decision. With `n` independent binary conditions, there are `2^n` combinations. MCC provides broad evidence about interactions among conditions, but its cost grows exponentially. Therefore, test designers need to understand MCC accurately, distinguish it from decision coverage, condition coverage, MC/DC, and pairwise testing, and know how to bound scope using constraints and risk prioritization.

Within `VALIDATION_TESTING_TEST_DESIGN`, this lesson focuses on decomposing logical expressions, building truth tables, calculating combination counts, selecting test data and assertions, handling infeasible combinations, evaluating the impact of short-circuit evaluation, and reporting coverage honestly.

## 1. Sub-Conditions and Logical Decisions

A logical expression typically has two layers:

- **Sub-condition (condition):** an atomic proposition that can take true or false, such as `is_member`, `cart_meets_minimum`, or `coupon_is_active`.
- **Decision:** an expression combining sub-conditions to produce a final outcome, such as allowing or rejecting a promotion.

Example:

```text
eligible = is_member AND cart_meets_minimum AND coupon_is_active
```

In the expression above, there are three sub-conditions:

1. `is_member`: is the customer a member?
2. `cart_meets_minimum`: does the cart value meet the threshold?
3. `coupon_is_active`: is the promo code valid?

The `eligible` decision is true only when all three conditions are true. However, if we only test the case where all three are true and one case where at least one condition is false, the team does not yet know how all different combinations are handled.

### 1.1. Decomposing Expressions into Atomic Conditions

Before calculating combinations, rewrite the expression into conditions that can be evaluated independently. Avoid treating a compound expression as a single condition if its internal components can vary independently.

Example:

```text
can_cancel = is_order_owner AND account_is_active AND order_is_cancellable
```

There are three sub-conditions. If `order_is_cancellable` is itself computed from `payment_is_pending OR before_carrier_handover`, determine the testing objective: treat that sub-expression as a single condition at the current level, or decompose further to test the deeper conditions. Scope must remain consistent with the objectives and structure being measured.

### 1.2. Conditions Must Have Definitions and Constructible Data

A condition like "customer is eligible" is not specific enough. It must be defined as observable criteria, such as belonging to an authorized membership tier. For each condition, identify:

- Data source and data type.
- How true/false values are determined.
- Boundary cases or unknown states.
- Whether conditions depend on each other.
- How to construct fixtures so the condition receives the desired value.

If a condition cannot be controlled independently, record the relationship and constraint rather than assuming every combination can occur.

## 2. What Is Multiple Condition Coverage?

MCC requires a test suite to execute every true/false value combination of the conditions in a decision. With `n` binary conditions, the full number of combinations is:

`N = 2^n`

For example, with three conditions A, B, and C, MCC requires all eight combinations. With four conditions it requires 16 combinations; with five conditions it requires 32 combinations.

MCC helps verify interactions among conditions. It is especially useful when a decision has multiple business branches or when multiple false conditions together lead to different outcomes, such as rejection-reason precedence.

### 2.1. Example Expression with Three Conditions

Suppose a decision is represented as follows:

```text
decision = (A AND B) OR C
```

In a business example:

- A: customer is a member.
- B: cart value meets the threshold.
- C: campaign has an exception rule applying to all customers.

The illustrative rule is: a customer is eligible if they are both a member and meet the threshold, or if the campaign has an exception applied. When `C = true`, the decision is accepted regardless of A and B. This is an illustrative rule; in a real product, exception privileges must be clearly defined.

### 2.2. Full Truth Table

| Test | A | B | C | `(A AND B) OR C` | Outcome |
|---|---|---|---|---|---|
| MCC-01 | False | False | False | False | Reject |
| MCC-02 | False | False | True | True | Accept |
| MCC-03 | False | True | False | False | Reject |
| MCC-04 | False | True | True | True | Accept |
| MCC-05 | True | False | False | False | Reject |
| MCC-06 | True | False | True | True | Accept |
| MCC-07 | True | True | False | True | Accept |
| MCC-08 | True | True | True | True | Accept |

The eight rows represent every combination of the three conditions. The table does not merely show one true outcome and one false outcome; it shows which condition or combination changes the decision.

### 2.3. Test Cases Must Verify Both Outcomes and Effects

When turning each truth-table row into a test case, record concrete data. For instance, `A = False` must be created using a non-member account; `B = True` must use a cart whose value meets the threshold; `C = True` must enable the exact campaign exception configuration.

Expected results should not stop at `decision = true/false` if the decision also produces business effects. For accepted cases, verify the promotion is applied exactly once and the amount is calculated accurately. For rejected cases, verify the appropriate reason and that state or order amounts are not modified outside the rules.

## 3. Exponential Combinatorial Growth

With `n` independent binary conditions, each condition has two values. The number of combinations is the product of the number of choices at each condition:

`2 × 2 × ... × 2 = 2^n`

Each time an independent binary condition is added, the number of combinations doubles.

### 3.1. Growth Table

| Number of Binary Conditions | MCC Combinations |
|---:|---:|
| 1 | 2 |
| 2 | 4 |
| 3 | 8 |
| 4 | 16 |
| 5 | 32 |
| 6 | 64 |
| 8 | 256 |
| 10 | 1,024 |
| 12 | 4,096 |
| 15 | 32,768 |
| 20 | 1,048,576 |

Three conditions can usually be tested exhaustively with a small table. With ten conditions, MCC already requires 1,024 combinations before factoring in boundary data, states, environments, and other variants. With twenty conditions, the combinations can exceed the execution and maintenance capacity of an ordinary suite.

### 3.2. Multi-Valued Conditions

If a condition does not merely have True/False but has multiple values, the theoretical combination count is the product of the value counts of each condition.

Example:

- `account_status`: 3 values (`ACTIVE`, `LOCKED`, `PENDING`).
- `payment_method`: 4 values.
- `region_type`: 2 values.

The number of combinations is `3 × 4 × 2 = 24`.

Do not use `2^n` for every multi-valued scenario. The `2^n` formula applies only when there are `n` binary conditions. If each condition has `v_i` values, the full combination count is `v_1 × v_2 × ... × v_n`.

### 3.3. Theoretical vs. Feasible Combinations

Multiplying choices yields the theoretical combination space. In real systems, constraints can make some combinations impossible, such as a `LOCKED` account status not being able to simultaneously have `is_active = true` if the two fields are synchronized by a mandatory rule.

Distinguish between:

- **Feasible combinations:** can be created according to the data model and system rules.
- **Infeasible combinations:** violate a confirmed constraint.
- **Hard-to-construct combinations:** can occur, though current environments or fixtures cannot yet produce them.

Hard-to-construct combinations are not infeasible combinations. Do not remove them from the denominator simply because data setup is complex.

## 4. Distinguishing MCC from Other Coverage Criteria

Different coverage criteria answer different questions. Names should not be used interchangeably.

| Criterion | Primary Requirement | Verification Level |
|---|---|---|
| Statement/Line coverage | Statements or lines are executed | Code execution |
| Decision/Branch coverage | Each decision has True and False outcomes | Decision outcome |
| Condition coverage | Each individual condition takes True and False | Individual condition values |
| Multiple Condition Coverage (MCC) | Every value combination of conditions is executed | Full combinations |
| MC/DC | Each condition proves it can independently change the decision | Independent condition effect |
| Pairwise coverage | Every pair of values across parameters is represented | Pairwise interactions |

### 4.1. MCC vs. Decision Coverage

Decision coverage only requires the final decision outcome to reach both True and False. For `(A AND B) OR C`, one test with `A=True, B=True, C=False` gives True and one test with `A=False, B=False, C=False` gives False, achieving decision coverage. Yet those two tests do not cover the remaining combinations.

MCC covers all condition combinations, thereby also demonstrating the achievable decision outcomes in the table. However, MCC's cost is much higher as condition counts increase.

### 4.2. MCC vs. Condition Coverage

Condition coverage requires each individual condition to take both True and False at least once. It does not require all combinations.

For example, the following two tests give A, B, and C both True and False:

| Test | A | B | C | Decision |
|---|---|---|---|---|
| CC-01 | False | False | False | False |
| CC-02 | True | True | True | True |

Condition coverage reaches 100% under this simple definition, yet only two of eight combinations ran. Interactions such as `A=False, B=True, C=False` remain untested.

### 4.3. MCC vs. MC/DC

MC/DC requires proving each condition can independently change the decision outcome while other conditions are held at appropriate values. MC/DC typically needs fewer tests than MCC, but does not cover all combinations.

For `(A AND B) OR C`, test pairs proving independent effects can be selected:

| Objective | First Test | Second Test | Proven Change |
|---|---|---|---|
| A affects decision | A=F, B=T, C=F → F | A=T, B=T, C=F → T | Only A changes, decision changes |
| B affects decision | A=T, B=F, C=F → F | A=T, B=T, C=F → T | Only B changes, decision changes |
| C affects decision | A=T, B=F, C=F → F | A=T, B=F, C=T → T | Only C changes, decision changes |

Pairs can share some tests. This example can be covered by four distinct vectors: `F,T,F`; `T,T,F`; `T,F,F`; and `T,F,T`. An MCC test suite still needs all eight vectors. Actual MC/DC test count depends on the expression, condition definitions, and constraints.

MC/DC is not simply "each condition has True and False". What matters is proving each condition independently changes the decision outcome. In domains with high assurance requirements, MC/DC has stricter application rules and evidence than this illustrative example.

### 4.4. MCC vs. Pairwise Testing

Pairwise testing ensures every pair of values across parameters appears at least once in the suite. It dramatically reduces tests when there are many parameters, but does not guarantee all multi-condition combinations.

With three binary conditions, a pairwise set can cover all A-B, A-C, and B-C pairs using a subset of combinations. That set still does not necessarily include all eight MCC combinations. If a defect occurs only when `A=True, B=False, C=True`, pairwise testing might miss that combination depending on the generated test set.

Pairwise is a controlled combination-reduction option, not another name for MCC. High-consequence multi-condition rules still need tests for specific combinations.

## 5. Practical Example: Promotion Application Decision

Suppose the approved rule in this example is:

1. The customer belongs to a membership group allowed to use the code.
2. The cart value must meet the minimum threshold.
3. The promo code must still be valid.
4. If all three conditions are true, the system applies the discount code.

Expression:

```text
can_apply = is_member AND cart_meets_minimum AND coupon_is_active
```

Let:

- A = `is_member`.
- B = `cart_meets_minimum`.
- C = `coupon_is_active`.

With three binary conditions, MCC has eight combinations.

### 5.1. MCC Table for the Promotion Rule

| Rule | A: Member | B: Meets Threshold | C: Code Valid | Accept Code? |
|---|---|---|---|---|
| R1 | Yes | Yes | Yes | Yes |
| R2 | Yes | Yes | No | No |
| R3 | Yes | No | Yes | No |
| R4 | Yes | No | No | No |
| R5 | No | Yes | Yes | No |
| R6 | No | Yes | No | No |
| R7 | No | No | Yes | No |
| R8 | No | No | No | No |

### 5.2. Turning Rules into Test Data

Suppose the cart threshold is 300,000 VND. Choose clear representative values to avoid unintentionally testing an out-of-scope boundary:

| Rule | Representative Data | Expected Result |
|---|---|---|
| R1 | Member; cart 350,000; valid code | Apply code and calculate discount at configured rate |
| R2 | Member; cart 350,000; expired code | Reject; expired-code reason per contract |
| R3 | Member; cart 250,000; valid code | Reject because threshold is not met |
| R4 | Member; cart 250,000; expired code | Reject per priority order if a rule exists; otherwise clarify expected result |
| R5 | Non-member; cart 350,000; valid code | Reject because membership requirement is not met |
| R6 | Non-member; cart 350,000; expired code | Reject per confirmed priority rule |
| R7 | Non-member; cart 250,000; valid code | Reject per confirmed priority rule |
| R8 | Non-member; cart 250,000; expired code | Reject per confirmed priority rule |

If the system only needs to return an accept/reject decision with no differing messages, rules R2–R8 may return the same rejection result. If displayed reasons, audit logs, or priority ordering are requirements, verify those differences with dedicated assertions.

### 5.3. Detailed Test Case

**TC-MCC-PROMO-04 — Member with below-threshold cart and expired code**

- **Objective:** Verify the rejection decision when both B and C are false, while checking prohibited side effects.
- **Rule:** R4.
- **Preconditions:** Account belongs to member group; order has no promotion applied yet; promo code is expired; minimum threshold is 300,000 VND.
- **Data:** Cart value 250,000 VND; code expired according to the test clock.
- **Action:** Customer applies the promo code.
- **Expected Result:** Code is not applied; response and reason follow the priority order confirmed by the business owner.
- **Assertions:** Discount amount equals 0; total amount is not reduced; code status on the order is not marked as used; no promotion transaction is created.
- **Evidence:** Response, order amount before/after, code status, and redemption record if any.

This test case proves a specific combination was executed. If only R1 and R2 are tested, the team does not know how the system behaves when both threshold and validity conditions fail together.

## 6. Infeasible Combinations and Constraints Between Conditions

Full MCC across all independent conditions can produce many combinations that cannot happen in the business domain. Before excluding a combination, verify the constraint and archive the justification.

### 6.1. Mutual Exclusion Constraints

For example, `payment_status` is a single-valued enum with values `PENDING`, `PAID`, `FAILED`. These three values cannot be true simultaneously. If represented as three independent Boolean conditions, there are eight combinations, yet many violate single-valuedness.

Model the enum as one multi-valued condition or apply an `exactly one` constraint rather than creating independent flags without describing their relationship.

### 6.2. Dependency Constraints

For example, `is_admin = true` may require the account to be authenticated. Then the combination `is_admin = true` and `is_authenticated = false` may be invalid under the model, but may only be excluded if the system and data sources enforce it.

If data is untrusted or spoofable, the supposedly infeasible combination can be an adversarial input needing testing. Valid data constraints do not automatically remove security testing needs.

### 6.3. How to Document Infeasible Combinations

For each excluded combination, record:

- Specific condition vector.
- Rule or constraint making it infeasible.
- Confirmation source: schema, state model, business rule, or invariant.
- How constraint enforcement is protected at the appropriate layer.
- Approver and source version if process requires it.

Do not record "does not happen in practice" as the sole reason. Low frequency does not mean infeasible.

### 6.4. Distinguishing Infeasible from Unconstructible in Environment

If a combination can occur but the test environment cannot create the data, that is an environment or fixture gap. Record a `blocked` status and remediation plan; do not delete the combination from the MCC denominator.

## 7. Short-Circuit Evaluation and Impact on Coverage

In some languages, `AND` and `OR` expressions use short-circuit evaluation: the system stops evaluating once the final outcome is already known.

Example:

```text
if A AND B:
    allow()
```

When `A = false`, the runtime may skip evaluating B. This has two implications:

- Input vectors may assign values to both A and B.
- Yet condition B may not actually be executed during that run.

Therefore, distinguish between input value combinations supplied and whether conditions were actually evaluated. Tools may measure condition coverage or decision coverage in ways affected by short-circuiting.

### 7.1. Designing Tests So Conditions Are Evaluated

If proving a condition was evaluated at both values is required, choose vectors that drive execution to that condition. For instance, with `A AND B`, a test with A true is needed so B is evaluated, while using appropriate vectors so the decision receives both True and False.

Do not assume that because a line of code executed, all conditions inside it were evaluated.

### 7.2. Impact of Condition Ordering

With `A AND B AND C`, if A is false then B and C might not be evaluated. Ordering can affect performance, raised errors, and side effects if conditions call functions or access dependencies.

Conditions used in decisions should preferably be side-effect-free checks. If a condition can throw errors or call services, treat execution order as part of the contract and test separately when necessary.

### 7.3. Do Not Alter Code Solely to Hit a Coverage Number

Do not rewrite expressions or disable short-circuiting merely so a tool reports higher condition coverage. First determine requirement criteria, behaviors to test, and appropriate measurement methods. Code changes must be driven by engineering requirements and risk assessment.

## 8. Controlling Combinatorial Explosion

As condition counts grow, choose a strategy matched to the required assurance level. Not every decision needs full MCC.

### 8.1. Keep Only Conditions That Affect the Decision

Review the expression and remove from the decision any variables that do not affect the outcome or belong to another processing part. Non-affecting conditions should not be counted in that decision's MCC space.

Do not exclude a condition simply because it is rare or hard to set up. Prove it has no effect on the decision or move it to another decision with its own scope.

### 8.2. Split Large Decisions into Smaller Decisions

A workflow may contain multiple sequential decisions. Example:

1. Authenticate identity.
2. Check permissions.
3. Check business conditions.
4. Compute result.

Splitting the model along business boundaries clarifies responsibilities and reduces combinatorial space within each decision. However, add integration tests for interactions between decisions if dependencies exist.

Do not split merely to reduce test count if conditions genuinely interact within the same decision and that interaction is a source of risk.

### 8.3. Use MC/DC When the Goal Is Independent Effect

If the requirement is to prove each condition can independently change the decision outcome, MC/DC may be more appropriate than full MCC. It usually reduces test count while still requiring data pairs that prove independence.

MC/DC does not replace MCC if specific requirements demand all combinations. State the chosen criterion and rationale clearly.

### 8.4. Use Pairwise When Interaction Risk Is Primarily Pairwise

Pairwise testing can reduce tests for many configuration or environment parameters. Use it only when risk and domain knowledge indicate higher-order interactions are low risk or covered by supplemental tests.

If a rule depends on three conditions all being true or all being false, add a test for that combination even if pairwise already covered every pair.

### 8.5. Use Risk-Based Selection

Prioritize combinations with:

- High consequences for money, permissions, data, or safety.
- Defect history or recent changes.
- Multiple interacting conditions.
- Boundary conditions or transitional states.
- Potential to create irreversible side effects.
- Impact on many users or dependent systems.

Document untested combinations and remaining risks. Do not report 100% MCC if only a risk-based subset was executed.

### 8.6. Use Decision Tables and Controlled Don't-Cares

If a condition does not affect a rule's action, a `-` (don't care) mark can merge columns. However, this is valid only when observed outcomes, messages, side effects, and traceability requirements do not vary with that condition.

Don't-cares in decision tables keep rules concise; they do not prove all combinations were executed. If the objective is MCC, the executed feasible vectors must still be identified.

## 9. Choosing Data and Assertions for Each Combination

A truth table only records True/False. Real test cases need constructible data and assertions capable of detecting defects.

### 9.1. Mapping True/False to Concrete Data

Example for the promotion rule:

| Condition | True | False |
|---|---|---|
| `is_member` | Account has an eligible membership tier | Account is outside the eligible group |
| `cart_meets_minimum` | Cart value is clearly above threshold | Cart value is clearly below threshold |
| `coupon_is_active` | Code is valid at test time | Code is expired at test time |

To test MCC, representative values should sit clearly inside partitions. Then supplement with separate BVA for exact cart threshold and exact code expiration time.

### 9.2. Keep Non-Target Factors Stable

When testing a vector, conditions outside the decision must be kept valid and stable. For example, when testing membership eligibility, ensure the account is logged in, the cart has a valid structure, and the payment system is ready.

If environments or dependencies introduce unexpected conditions, tests might not reach the decision under test. Use controlled fixtures or simulators and record initial-state evidence.

### 9.3. Assertions for Decisions and Effects

For each combination, verify:

- The decision outcome is right.
- Response codes or reasons match if required by contract.
- Business data is modified accurately or preserved unchanged.
- Side effects occur or do not occur as specified.
- No duplicate effects are created.
- Final state aligns with the rules.

Do not assert only a Boolean variable if the decision triggers real actions such as granting access, applying discounts, approving requests, or capturing payment.

### 9.4. Expected Results Must Be Independent

Do not call the SUT's own expression to calculate the expected result. If code checks `A && B || C`, tests should not reuse `evaluateEligibility()` as the sole oracle.

Expected results can come from a reviewed truth table, approved rules, or reference datasets. For complex logic, use an independent table or check confirmed properties.

## 10. Test Design Process Under MCC

### Step 1: Select the Decision and Define Scope

Identify a specific decision in requirements, an API, or a logic block. Record the requirement ID, version, objective, and condition boundaries.

### Step 2: Decompose Atomic Conditions

List each condition, value type, data source, and True/False definition. Clarify expressions and operator precedence with parentheses when needed.

### Step 3: Identify Dependencies and Constraints

Check whether conditions are independent or have logical, state, or data relationships. Document infeasible combinations and confirmation sources.

### Step 4: Calculate Combination Count

With `n` independent binary conditions, compute `2^n`. With multi-valued conditions, use the product of choice counts. Use this number to evaluate feasibility and choose an appropriate criterion.

### Step 5: Build a Truth Table or Decision Table

List condition vectors, decision outcomes, and actions. For complex expressions, compute intermediate sub-parts to avoid table errors.

### Step 6: Choose Coverage Criterion

Decide whether full MCC, MC/DC, pairwise, condition/decision coverage, or a risk-based subset is needed. Document the rationale and limitations.

### Step 7: Create Concrete Data

Map each selected vector to reproducible accounts, states, values, configurations, or timestamps. Use EP/BVA for range or numeric conditions.

### Step 8: Write Expected Results and Assertions

Check decision, outputs, state, data, and side effects. Obtain oracles from independent sources.

### Step 9: Execute and Gather Evidence

Record actual vectors, data, observed results, test status, and evidence. Verify tests actually produced the intended condition values.

### Step 10: Report Gaps

List executed vectors, unexecuted feasible vectors, infeasible vectors, blocked tests, and remaining risks. Never report a percentage without a clear denominator.

## 11. Example with More Conditions and Criterion Selection

Suppose a profile update operation is allowed only when:

`allowed = authenticated AND (is_owner OR is_admin) AND account_active AND not_locked`

There are five binary conditions: `authenticated`, `is_owner`, `is_admin`, `account_active`, `not_locked`. Treating them as independent inputs, full MCC requires `2^5 = 32` vectors.

However, constraints may exist: an unauthenticated user cannot be identified as an owner from trusted session data; a `LOCKED` account might simultaneously have `account_active = true` if the two concepts are separated (account still exists but login is locked). Clarify meanings before excluding combinations.

### 11.1. Why Testing Each Condition Individually Is Insufficient

If a suite contains tests for:

- Unauthenticated.
- Authenticated.
- Owner.
- Admin.
- Active account.
- Locked account.

then each condition may have received both values. Yet that does not prove combinations among ownership, admin role, authentication, and account status are handled accurately.

### 11.2. Selecting a Risk-Based Test Subset

If running all 32 vectors is not possible, prioritize:

- Authenticated user, owner, active account, and not locked: allow.
- Authenticated user, non-owner, non-admin: deny.
- Authenticated user, admin, active account: allow per policy.
- Unauthenticated user with spoofed `is_owner` data: deny.
- Owner whose account is locked: deny if lock policy applies.
- Non-owner who is admin: verify admin scope per rules.
- Active account that is operation-locked: verify `not_locked` guard.

This set is not full MCC. Reports must accurately label it as a risk-based test set or combined criterion, stating the number of feasible vectors executed and the uncovered portion.

## 12. Measuring and Reporting MCC

An MCC report must clearly specify:

- Decision and list of counted conditions.
- How many values each condition has.
- Total theoretical combinations.
- Number of feasible combinations per constraints.
- Number of executed vectors.
- Number of excluded vectors and justifications.
- Number of vectors blocked due to environment or data.
- Assertion results and evidence.

### 12.1. Coverage Formula

For a set of binary conditions, report:

`MCC coverage = feasible combinations executed / total feasible combinations × 100%`

The denominator must be determined from a reviewed constraint model. If there are no infeasible combinations, the denominator is `2^n`. If constraints exist, document how the feasible set was determined.

Do not count vectors merely created in test data without executing up to the decision. Do not count blocked tests as covered. A written test case not yet run is in design status, not execution evidence.

### 12.2. Sample Report for Three Conditions

| Status | Combination Count |
|---|---:|
| Total theoretical combinations | 8 |
| Confirmed infeasible combinations | 1 |
| Feasible combinations | 7 |
| Executed feasible combinations | 6 |
| Unexecuted feasible combinations | 1 |
| MCC coverage | 6/7 = 85.7% |

These numbers are illustrative. List the specific infeasible vector and its justification rather than just stating a count. If one of the seven combinations has not run due to environment issues, clearly report its `blocked` status.

### 12.3. Reporting Assertions Separately from MCC

Do not infer assertion coverage from MCC coverage. A review matrix can be added:

| Rule | Executed? | Decision Assertion | Side-Effect Assertion | Evidence |
|---|---|---|---|---|
| R1 | Yes | Pass | Pass | Response and order data |
| R2 | Yes | Pass | Insufficient | Code status not checked |
| R3 | Yes | Pass | Pass | Response and total amount |

The example shows a rule can be executed while assertions remain insufficient. Reports should keep both perspectives separate.

## 13. Common Mistakes When Applying MCC

| Mistake | Consequence | Fix |
|---|---|---|
| Confusing condition coverage with MCC | Misses many combinations | Build truth tables and count executed vectors |
| Confusing pairwise with MCC | Falsely believes all combinations were tested | Label criterion accurately and add high-risk combinations |
| Failing to decompose atomic conditions | Wrong denominator and hard to control | Define conditions clearly per decision |
| Assuming all conditions are independent | Generates impossible vectors or wrongly excludes valid ones | Model dependencies and constraints |
| Treating hard-to-create data as infeasible | Hides environment gaps | Mark blocked and resolve fixtures |
| Ignoring short-circuiting | Conditions may remain unevaluated | Select appropriate vectors and understand tool measurement |
| Asserting only Boolean outcomes | Misses invalid side effects | Verify state, data, and related effects |
| Expected results reuse SUT logic | Both share the same bug and tests still pass | Use independent oracles |
| Generating all combinations without prioritization | Suite becomes huge and hard to maintain | Choose MCC, MC/DC, pairwise, or risk-based by objective |
| Excluding vectors without justification | Coverage reported falsely high | Save constraints and confirmation sources |
| Reporting 100% MCC on a subset | Readers misunderstand evidence | State denominator, feasible vectors, and limitations |

## 14. Checklist Before Finalizing a Logical-Condition Test Suite

- [ ] Decision and source requirements are clearly identified.
- [ ] Each atomic condition has a True/False definition and constructible data.
- [ ] Logical expression and operator precedence are explicitly written with parentheses where needed.
- [ ] Condition count and theoretical combination count are calculated accurately.
- [ ] Multi-valued conditions use the product of choice counts rather than mechanically applying `2^n`.
- [ ] Dependencies and infeasible combinations have confirmed justifications.
- [ ] MCC is distinguished from decision, condition, MC/DC, and pairwise coverage.
- [ ] Short-circuit evaluation is considered when measuring whether conditions are actually evaluated.
- [ ] Coverage criterion is selected based on requirements and risk.
- [ ] Selected vectors map to reproducible data.
- [ ] Assertions verify decision outcomes and required business effects.
- [ ] Expected results come from an independent oracle.
- [ ] Boundary values are tested separately when conditions depend on thresholds.
- [ ] Executed, unexecuted, infeasible, and blocked vectors are reported separately.
- [ ] Remaining gaps and risks are documented honestly.

MCC helps teams see the full combination of condition values in a decision, uncovering interactions that testing individual conditions alone can miss. However, combinations grow by `2^n` for independent binary conditions, so choose a coverage criterion aligned with risk levels and execution capacity. Whether using full MCC or a subset via MC/DC, pairwise, or risk-based testing, every test still requires concrete data, an independent oracle, meaningful assertions, and clear reporting of what behavior was verified.
