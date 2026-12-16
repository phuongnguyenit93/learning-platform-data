# Improving Test Oracles Based on Surviving Mutants

Mutation testing creates small variants of a program by changing an operator, condition, expression, or statement. Each variant is called a **mutant**. The test suite is executed against each mutant to see whether tests detect the behavioral change. If a test fails on the mutant, the mutant is **killed**. If all tests still pass, the mutant is a **survived mutant**.

A surviving mutant is a signal to investigate test quality. Either tests never executed the modified code, inputs failed to trigger a difference, the difference did not propagate to observable outputs, or the oracle did not check the altered attribute. It is also possible the mutant is behaviorally equivalent within the valid input domain. Therefore, never immediately add assertions or tweak expected results merely to boost the mutation score.

An **oracle** is the mechanism deciding whether actual outcomes satisfy expected outcomes. Oracles can inspect return values, persisted data state, invariants, events, side effects, contracts, or relationships across executions. Improving oracles based on surviving mutants is the process of finding the difference a mutant introduces, identifying the affected requirement or invariant, and adding inputs and evidence strong enough to distinguish correct from faulty behavior.

Within **VALIDATION_TESTING_TEST_DESIGN**, every test case must have inputs, expected results, and traceability. This exercise combines equivalence partitioning, boundary value analysis, decision tables, state transitions, and risk-based testing to turn a surviving mutant into a targeted, purposeful test.

## 1. Mutation Testing and Surviving Mutants

Mutation testing evaluates a test suite's fault-detection capability by intentionally injecting small changes into the program. Changes mimic common programming mistakes, such as:

- Changing greater-than-or-equal to strictly greater-than.
- Changing addition to subtraction.
- Changing AND to OR.
- Removing an authorization check.
- Altering a return value.
- Removing a state-update call.
- Altering loop bounds.
- Removing an audit log or event emission call.

Each mutant typically represents a single change. The mutation testing tool generates mutants, runs the test suite, and classifies outcomes by execution reachability and observed results.

### 1.1. Common Mutant Statuses

| Status | Meaning | How to Handle |
|---|---|---|
| Killed | A test detected the mutant via failed assertion or violated behavior | Record that the test distinguished the mutant |
| Survived | Related tests still passed | Investigate execution path, data, and oracle |
| No coverage / Not reached | Tests did not execute the mutant location as measured by tool | Add or select tests traversing that path |
| Timed out | Execution exceeded timeout limit | Verify whether timeout reflects contract violation or environment |
| Compile error / Invalid | Mutant did not produce a valid program | Do not count as evidence that oracle detected a bug |
| Equivalent | Mutant produces no observable difference within supported behavior | Document rationale and exclude from score per agreed policy |
| Inconclusive | Result tainted by flaky tests, environment, or tool errors | Stabilize execution conditions and re-run |

Exact status names vary by tool. Understand report semantics before aggregating metrics.

### 1.2. A Surviving Mutant Does Not Always Mean a Missing Test

A mutant can survive for several reasons:

1. No test executes the mutated code segment.
2. Tests execute it, yet inputs do not trigger differing conditions.
3. Mutant produces a different intermediate value that gets overwritten or does not affect output.
4. Difference propagates outward, yet the oracle ignores that attribute.
5. Difference is unobservable across the supported input domain.
6. Tests did not run reliably or verdicts are untrustworthy.

Only behavioral gaps or weak oracles call for adding or revising tests. Equivalent mutants should be classified and explained rather than chased with meaningless assertions.

## 2. Distinguishing Test Inputs from Oracles

Inputs and oracles serve two distinct roles.

- **Input:** creates the conditions for the program to take the path and potentially expose the difference introduced by the mutant.
- **Oracle:** observes outcomes and decides whether that difference violates requirements.

For example, with a free-shipping threshold of 400,000 VND:

- Input 250,000 VND verifies below-threshold behavior.
- Input 500,000 VND verifies above-threshold behavior.
- Input exactly 400,000 VND distinguishes greater-than-or-equal from strictly greater-than.
- The oracle must check shipping fee equals 0 right at the threshold, not just that the API returned HTTP 200.

Adding inputs without checking the differing attribute leaves the mutant alive. Conversely, a strict oracle cannot kill a mutant if inputs never traverse the mutated condition.

## 3. Three Conditions to Expose a Mutant's Difference

To kill a mutant, tests generally require three conditions:

1. **Reachability:** a test executes the mutated statement or expression.
2. **Infection:** input causes the mutant to enter a different internal state or value than the original program.
3. **Propagation:** that difference propagates to an externally observable outcome.

Finally, the oracle must inspect that observable outcome. The flow looks like:

~~~text
Test input
    |
    v
Reach mutant location?
    | no
    +------> Mutant not reached
    |
   yes
    v
Input activates the changed behavior?
    | no
    +------> No infection
    |
   yes
    v
Does the difference affect observable behavior?
    | no
    +------> No propagation / possibly equivalent
    |
   yes
    v
Does the oracle check that behavior?
    | no
    +------> Weak or incomplete oracle
    |
   yes
    v
Mutant should be killed
~~~

These three conditions prevent misdiagnosis. If the mutant is never reached, adding assertions to an unrelated test accomplishes nothing. If inputs fail to trigger infection, design new inputs. If outputs differ yet assertions pass, strengthen the oracle.

### 3.1. Reachability: Does a Test Execute the Mutant Location?

For instance, a refund branch runs only when payment is in CAPTURED state. If tests only use PENDING payments, mutants in refund logic never run.

Reachability evidence can come from:

- Line or branch coverage.
- Traces or logs with correlation IDs.
- Spies confirming related components were invoked.
- Mutation tool instrumentation results.
- Verified test setup and state transitions.

Line coverage proves only execution, not that inputs infected state or that oracles were strong enough.

### 3.2. Infection: Does the Input Make Mutant Differ from Original?

Suppose original code checks quantity greater than or equal to 1, while the mutant checks quantity greater than 1. Tests using quantity = 5 produce identical outcomes on both versions.

Only input quantity = 1 separates the two:

- Original program accepts.
- Mutant rejects.

This is where boundary value design applies. If the input domain has other constraints, verify quantity = 1 is genuinely valid per requirements.

### 3.3. Propagation: Does the Difference Reach the Oracle?

A mutant might alter a temporary variable that is overwritten before returning. Tests then observe no output change.

Example:

~~~text
discount = calculate_discount()
discount = 0
total = subtotal - discount
~~~

If a mutant modifies only the first discount calculation line, the final result remains subtotal because the value was overwritten. This may be a mutant producing no observable difference on that path. Analyze data flow before blaming a weak oracle.

## 4. Classifying Why a Mutant Survived

Before editing tests, identify the likeliest cause.

| Root Cause Group | Signal | Priority Action |
|---|---|---|
| Missing reachability | No test executes the mutant | Add or extend tests to traverse that path |
| Non-distinguishing input | Reached, yet original and mutant yield same condition result | Add boundary values, equivalence classes, or condition combinations |
| Weak oracle | Outcomes differ yet assertions still pass | Check exact outputs, state, invariants, or side effects |
| Missing propagation | Differing value affects no observable behavior | Determine if mutant is equivalent in that context |
| Equivalent mutant | No valid input yields observable difference | Document evidence, exclude from denominator per policy |
| Unreliable test | Flaky, blocked, broken fixtures, or bad environment | Stabilize test before evaluating mutations |

A mutant can span multiple groups. For example, tests neither traverse a branch nor check beyond status codes. Address the causal chain rather than sticking on one label and stopping.

## 5. Inspecting the Mutant Before Adjusting the Oracle

When a mutation report highlights a surviving mutant, open the diff to see the exact change.

Record:

- Modified file, class, function, and location.
- Applied mutation operator.
- Original expression.
- Mutated expression.
- Call paths reaching that location.
- Related inputs and states.
- Related requirements or invariants.
- Which tests ran.
- Which outcome should have differed.

Example:

~~~text
Original:
if (subtotal >= freeShippingThreshold)

Mutant:
if (subtotal > freeShippingThreshold)

Potential behavior difference:
An order whose eligible subtotal equals the threshold
is charged shipping by the mutant.
~~~

Reading just the operator name is insufficient. Understand the data domain, rounding rules, upstream guards, and how results are consumed.

### 5.1. Check Requirements Before Updating Tests

Ask:

- Does the requirement place equality on the accepted side?
- Does the threshold apply before or after discounts?
- Are values calculated in minor currency units or decimals?
- Are there regional or customer-tier conditions?
- Do feature flags alter the rule?

If requirements are unclear, clarify expected behavior before writing assertions. Mutation testing is not a tool for guessing business policy.

## 6. Improving Inputs to Trigger Mutants

When a mutant survives because inputs fail to differentiate it, select inputs producing different outcomes between the original program and the mutant.

Useful techniques:

- Equivalence partitioning: pick representatives from valid and invalid classes.
- Boundary value analysis: test just below, at, and just above thresholds.
- Decision tables: pick condition combinations that flip outcomes.
- State transitions: establish initial states enabling the mutated transition.
- Combinatorial testing: select pairs or groups of interacting values.
- Risk-based testing: prioritize inputs with high business impact.

### 6.1. Boundary Values

If a mutant alters an operator at threshold T, typically examine:

| Position | Input | Goal |
|---|---:|---|
| Below threshold | T - 1 unit | Verify lower side |
| At threshold | T | Distinguish comparison operator |
| Above threshold | T + 1 unit | Verify upper side |

Units must match the data type and business domain. For VND currency it may be 1 VND; for time it may be 1 millisecond or the specified unit; for integer quantities, 1 unit.

### 6.2. Equivalence Partitioning

If a mutant changes how a data class is handled, pick representatives from each meaningful partition:

- Valid values.
- Invalid values.
- Missing values.
- Null values if supported.
- Out-of-domain values.
- Syntactically valid yet semantically invalid values.

No need to generate thousands of inputs if one representative distinguishes behavior. Still, verify the assumption that values in the same class truly share the same outcome per requirements.

### 6.3. Decision Tables

Mutants altering compound conditions may surface only under specific combinations.

For example, reading an invoice requires both:

- User holds invoice.read permission.
- Invoice belongs to user's tenant.

The true rule is AND. If a mutant changes AND to OR, tests where both conditions are true will miss it. Add cases where only one condition holds.

| Has Permission? | Matching Tenant? | Expected |
|---|---|---|
| Yes | Yes | Allow |
| Yes | No | Deny |
| No | Yes | Deny |
| No | No | Deny |

### 6.4. State Transitions

Mutants inside state transitions need an initial state and event triggering that exact transition.

Example payment:

- PENDING can transition to CAPTURED when provider confirms success.
- PENDING can transition to FAILED when provider declines.
- CANCELLED must not transition to CAPTURED if forbidden by contract.

A test that only creates a new payment and reads its state never traverses the transition branch. Initialize state, send the event or invoke the action under right conditions, and verify final state.

## 7. Improving Oracles: What Should Be Verified?

Oracles must reflect requirements or invariants, not merely that an operation ran.

Common oracle types:

| Oracle | Checks | Example |
|---|---|---|
| Exact value | Concrete value | Total equals 375,000 VND |
| Range / boundary | Value within bounds | p95 stays under threshold |
| Invariant | Condition always holding | One idempotency key creates one payment |
| Contract | Component agreement | Fields, statuses, schemas, and semantics |
| State | State after operation | Payment transitions from PENDING to CAPTURED |
| Side effect | Permitted side effects | Emits exactly one confirmation event |
| Metamorphic | Relation across multiple runs | Retrying same key creates no new transaction |
| Security | Permissions and data boundaries | Never returns another tenant's invoice |

### 7.1. Avoid Request-Success-Only Oracles

Assertions like HTTP 200 or status = success are usually insufficient for business requirements.

Example:

~~~text
Weak:
assert response.status == 200
assert response.body.status == "success"

Stronger:
assert response.status == 200
assert response.body.shippingFee == 0
assert response.body.grandTotal == expectedTotal
assert persistedOrder.shippingFee == 0
assert persistedOrder.grandTotal == expectedTotal
~~~

Stronger oracles verify both data returned to users and persisted state. Not every test needs direct database access; pick evidence fitting the test layer and contract.

### 7.2. Verify Invariants Rather Than Implementation Details

Example invariants:

- Total amount equals sum of components per published rules.
- One payment operation creates one debit.
- Users cannot access resources outside their tenant.
- Total coupon uses never exceed quota.
- Terminal states never revert to active states if forbidden by contract.

Do not assert an internal method must be called exactly three times if call counts are not part of the contract. Overly tight implementation assertions kill mutants yet make tests brittle and block refactoring.

### 7.3. Verify Side Effects

An API can return the right response while emitting wrong events or writing duplicate records. When requirements cover side effects, oracles must check:

- Events emitted with right type and payload.
- Events not emitted multiple times.
- Audit records contain accurate content.
- Queues or outboxes hold the right message count.
- Transactions and data states remain consistent.
- No side effects when operations are rejected.

### 7.4. Verify Final and Intermediate States

A test reading only the response can miss persisted state bugs. A test reading only final state can miss wrong intermediate events or duplicate side effects.

Match oracles to requirements:

- State transitions verify before and after states.
- Async workflows verify accepted and completed states.
- Transactions verify commit/rollback.
- Access control verifies both response and zero data disclosure.

## 8. Integrated Example 1: Mutant at Free-Shipping Threshold

Suppose the requirement states:

> Orders with an eligible subtotal of 400,000 VND or more receive free shipping. Eligible subtotal is the value after item discounts and before taxes and shipping fees.

Original code:

~~~text
if eligibleSubtotal >= 400000:
    shippingFee = 0
else:
    shippingFee = regionalFee
~~~

Mutant:

~~~text
if eligibleSubtotal > 400000:
    shippingFee = 0
else:
    shippingFee = regionalFee
~~~

### 8.1. Why Do Current Tests Fail to Kill the Mutant?

Suppose the suite has only:

| Test | Eligible Subtotal | Expected |
|---|---:|---|
| Below threshold | 250,000 | Fee charged |
| Above threshold | 500,000 | Free |

Both tests yield the same outcome on the original program and the mutant. Tests reached the condition yet failed to trigger a difference. This is a boundary input gap.

### 8.2. Adding Distinguishing Inputs

| Test ID | Eligible Subtotal | Expected Shipping Fee |
|---|---:|---|
| SHIP-MUT-001 | 399,999 | Per regional fee table |
| SHIP-MUT-002 | 400,000 | 0 VND |
| SHIP-MUT-003 | 400,001 | 0 VND |

Input 400,000 makes the original program and the mutant behave differently.

### 8.3. Strengthening the Oracle

Check more than just shipping fee. Verify:

- Eligible subtotal is computed properly after discounts.
- Shipping fee equals 0 right at the threshold.
- Grand total equals subtotal plus applicable taxes and fees.
- Checkout response displays accurately.
- Persisted order preserves the exact fee breakdown.

If requirements specify refunds use the saved fee breakdown, add refund tests at the appropriate layer.

### 8.4. Complete Test Case

| Field | Content |
|---|---|
| Test ID | TC-SHIP-BOUNDARY-400000 |
| Requirement | REQ-SHIP-FREE-THRESHOLD |
| Objective | Verify free shipping threshold is inclusive of 400,000 |
| Preconditions | Regional fee table has positive fee; coupons and taxes controlled |
| Input | Eligible subtotal = 400,000 VND |
| Action | Create order and request preview or checkout |
| Expected | Shipping fee = 0; grand total matches breakdown |
| Oracle | Response, order state, and fee breakdown |
| Mutation target | Operator >= mutated to > |
| Traceability | REQ-SHIP-FREE-THRESHOLD, miscalculated-fee risk |

After adding the test, re-run against the original program and the mutant. Expected outcome: original passes, mutant fails on shipping fee or grand total assertions.

## 9. Integrated Example 2: Mutant in Authorization Conditions

Requirement:

> Users may read an invoice only if they have invoice.read permission and the invoice belongs to the user's tenant.

Original code:

~~~text
if hasInvoiceReadPermission AND invoice.tenantId == user.tenantId:
    allow()
else:
    deny()
~~~

Mutant replaces AND with OR:

~~~text
if hasInvoiceReadPermission OR invoice.tenantId == user.tenantId:
    allow()
else:
    deny()
~~~

### 9.1. What Might Current Tests Lack?

If tests use only an authorized user and a same-tenant invoice, both original code and mutant allow access. The mutant survives because only the happy path was tested.

### 9.2. Adding Distinguishing Combinations

| Permission | Tenant Match | Expected |
|---|---|---|
| Yes | Yes | Allow |
| Yes | No | Deny |
| No | Yes | Deny |
| No | No | Deny |

The middle two rows distinguish AND from OR.

### 9.3. Strengthening Security Oracles

For denied cases, check more than status 403. Verify:

- Response contains no invoice data.
- No invoice file or download link is generated.
- No business side effects occur beyond policy-required audits.
- No other tenant's data leaks via caches or secondary responses.
- Audit event records denied access if required by requirements.

Tests should use two tenants with recognizable marker data to detect leaks. Oracles must verify both confidentiality and rejection behavior.

## 10. Integrated Example 3: Mutant in Monetary Rounding

Suppose a requirement specifies amounts are rounded to the nearest VND after applying discounts per a defined rule. A mutant changes the rounding mode or application order.

Existing tests might use only round numbers evenly divisible, causing both calculations to yield identical results.

### 10.1. Creating Distinguishing Inputs

Pick inputs yielding fractional parts right at rounding points:

- Unit prices with fractional parts if allowed by the system.
- Quantities greater than one.
- Discount rates yielding fractional remainders.
- Multiple line items to distinguish per-line rounding from order-total rounding.

### 10.2. Verifying Expected Results Independently

Expected values should be computed from requirements using independent calculations or product-owner-confirmed examples. Never copy the production algorithm into the test oracle, as the same defect would appear in both.

### 10.3. Verifying Related Invariants

- Sum of line items equals total lines per rounding policy.
- Discount never exceeds subtotal.
- Grand total matches breakdown.
- Refunds and invoices follow the same published storage rules.

## 11. Strengthening Oracles Using Multiple Evidence Sources

An oracle can combine multiple sources as long as each verifies a meaningful part of the requirement.

### 11.1. Output Oracle

Inspect responses or return values:

- Status and error codes.
- Calculated values.
- Element lists.
- Ordering if contractually guaranteed.
- Required fields, nullability, and formatting.

### 11.2. State Oracle

Inspect persisted state:

- Created or updated records.
- Accurate state transitions.
- No duplicates.
- Transaction rollback on errors.
- Cross-table data consistency.

### 11.3. Interaction and Side-Effect Oracle

Verify interactions only when part of the contract or appropriate evidence:

- Events emitted.
- Messages enqueued.
- Audits written.
- Notifications scheduled.
- Provider calls carrying idempotency keys.

Avoid asserting every internal method call. Verify only business-meaningful or contractual interactions.

### 11.4. Metamorphic Oracle

When absolute outputs are hard to compute, check relationships across multiple runs.

Examples:

- Resending the same idempotency key and payload creates no extra payment.
- Reordering input items leaves totals unchanged when order has no effect.
- Increasing quantity with fixed unit price scales subtotal linearly unless tiered discounts apply.
- A user cannot see another tenant's data regardless of filter or pagination changes.

Metamorphic relations must derive from requirements. Never assume linearity, commutativity, or idempotence unless business rules guarantee it.

## 12. Evaluating Equivalent Mutants

An equivalent mutant produces no observable difference within the supported input domain and behavior. It is not a mutant killed by tests; it is a variant indistinguishable by any valid test because no behavioral difference exists to detect.

For example, a mutant changes a branch that can never execute because input invariants always preclude that condition. Or two syntactically different expressions are equivalent over constrained integers.

### 12.1. Evaluation Method

1. Read the mutation diff.
2. Identify the valid input domain.
3. Inspect preconditions and invariants.
4. Analyze paths and propagation.
5. Check whether any valid input produces a differing outcome.
6. If none exists, document rationale and evidence.
7. Request review if the decision significantly impacts mutation scores or risk.

Never declare a mutant equivalent merely because writing a test is inconvenient. "Have not found a distinguishing input yet" is not the same as "no distinguishing input exists."

### 12.2. Recording Equivalent Mutants

| Field | Content |
|---|---|
| Mutant ID | Identifier from tool |
| Location | File and expression |
| Original / mutant | Exact change |
| Input domain | Supported input domain |
| Equivalence rationale | Why no difference is produced |
| Evidence | Invariants, proof, tests, or analysis |
| Reviewer | Confirming reviewer |
| Status | Equivalent / pending review |

Retaining records avoids re-investigating the same mutant on later runs and prevents arbitrary exclusions to inflate scores.

## 13. Mutation Score and Interpretation

A commonly used formula:

\[
\text{Mutation score} =
\frac{\text{Killed mutants}}
{\text{Valid mutants} - \text{Equivalent mutants}}
\times 100\%
\]

Example:

- 100 valid mutants.
- 8 confirmed equivalent mutants.
- 72 killed mutants.
- 20 surviving mutants.

Then:

\[
\text{Mutation score} =
\frac{72}{100-8}\times100\%
\approx78.26\%
\]

Tools handle no-coverage, timeouts, compile errors, and invalid mutants differently. Reports must state denominator rules and excluded statuses. Never count compile-error mutants as killed when tests never detected behavioral changes.

### 13.1. Mutation Score Is Not the Sole Goal

A high mutation score does not prove:

- Requirements are fully covered.
- Production data is well represented.
- Security and usability were tested.
- Tests are non-flaky.
- Oracles accurately reflect business policy.
- Zero bugs exist outside supported mutation operators.

A low score can highlight helpful gaps, yet can also reflect equivalent mutants, ill-suited operators, or low-criticality code.

### 13.2. Prioritizing by Risk

Prioritize mutants in:

- Monetary calculations, quotas, and transactions.
- Authorization and tenant isolation.
- Critical state transitions.
- Idempotency and retries.
- Data validation.
- Recovery and error-handling logic.
- Rules with severe consequences if wrong.

Do not invest heavily in killing every mutant in low-impact utility code if cost is high and assurance gain is minimal.

## 14. Avoiding Oracle Overfitting

A test can kill a mutant yet still be a poor test if it asserts non-contractual implementation details.

Examples:

- Asserting private methods are called in a fixed order when order has no contractual impact.
- Asserting internal helper call counts instead of business outcomes.
- Comparing whole objects containing unstable timestamps or volatile fields.
- Asserting exact log sentence wording rather than defined error codes or events.
- Taking full-page snapshots when only one component needs verification.

### 14.1. Just-Right Oracles

Oracles should:

- Check the attribute broken by the mutant.
- Protect a requirement or invariant.
- Observe at an appropriate boundary.
- Avoid depending on unpromised internal structure.
- Be specific enough to distinguish right from wrong.

For example, for a mutant dropping an OrderConfirmed event, the test should verify the contract-defined event was emitted once after commit. There is no need to verify an internal service invoked a specific helper if that call is not contractual.

### 14.2. Never Modify Tests to Validate a Mutant

Never change expected results to match a mutant's output. Derive correct outputs from requirements, decision tables, approved formulas, or independent invariants.

If a requirement is ambiguous, stop at a clarification question. An assertion built on a false assumption may kill a mutant while making the product worse.

## 15. Workflow for Investigating a Surviving Mutant

Follow this workflow for each prioritized mutant:

1. Confirm the test suite passes on the original program.
2. Read the mutation report and mutant diff.
3. Identify the operator and modified location.
4. Locate related requirements, business rules, or invariants.
5. Check which tests ran and whether the mutant was executed.
6. Check whether current inputs trigger a difference.
7. Analyze whether the difference propagates to outputs or state.
8. Classify root cause: reachability, input, propagation, oracle, equivalent, or inconclusive.
9. Choose the fix: add input, adjust setup, strengthen assertions, check side effects, or record equivalent.
10. Write a test case with independent inputs and expected results.
11. Run the new test against the original program.
12. Re-run the mutant and confirm it is killed by the intended assertion.
13. Run related regressions to ensure the new test breaks nothing else.
14. Update traceability and mutation records.

Never add random assertions all at once. Each change should be purposeful so you know what killed the mutant.

## 16. Surviving Mutant Analysis Template

~~~text
Mutation ID:
Requirement / Risk ID:
Component:
Location:

Original expression:
Mutated expression:
Mutation operator:

Related tests:
Reached by current suite?:
Input activates difference?:
Difference propagates?:
Observable property:
Current oracle:

Survival classification:
  - Not reached
  - Input does not distinguish
  - Weak oracle
  - No propagation
  - Equivalent candidate
  - Inconclusive

Required action:
  - Add input
  - Modify setup
  - Strengthen oracle
  - Add side-effect/state assertion
  - Confirm equivalent
  - Stabilize test/environment

Expected result:
Evidence:
New or updated Test ID:
Reviewer:
~~~

This template turns a mutation report into a reviewable, traceable test decision.

## 17. Test Case Template After Improving the Oracle

| Field | Content |
|---|---|
| Test ID | TC-MUT-ORACLE-001 |
| Mutation ID | MUT-PRICE-014 |
| Requirement ID | REQ-SHIP-FREE-THRESHOLD |
| Risk ID | RISK-INCORRECT-SHIPPING-FEE |
| Objective | Distinguish free-shipping condition exactly at threshold |
| Preconditions | Region has positive fee; no other free-shipping rules apply |
| Input | Eligible subtotal exactly equal to threshold |
| Action | Create preview or checkout |
| Expected | Shipping fee equals 0; accurate grand total |
| Oracle | Response breakdown and persisted order per contract |
| Mutant expected | Operator > causes fee to be charged |
| Traceability | Requirement, risk, mutant record, and test run |

## 18. Integrated Exercise: Improving Oracles for Checkout

Suppose a checkout change is tested by existing tests:

- Order below threshold incurs fee.
- Order above threshold gets free shipping.
- Checkout returns HTTP 200.
- Response has status = success.

The mutation tool reports surviving mutants:

1. Changed >= to > on free-shipping threshold.
2. Removed coupon discount subtraction step.
3. Changed order-ownership permission check from AND to OR.
4. Removed emitting OrderConfirmed event.
5. Changed status CAPTURED to PENDING after provider success.

### 18.1. Analyzing Each Mutant

| Mutant | Why Could Old Tests Pass? | Input or State to Add | Oracle to Strengthen |
|---|---|---|---|
| Threshold >= to > | Only low and high values tested | Eligible subtotal exactly at threshold | Shipping fee and grand total |
| Removed coupon deduction | Tests checked only status success | Order with valid coupon | Discount, payable total, and persisted order data |
| AND to OR | Only authorized user in same tenant tested | Only one of the two conditions true | 403, no data leak, no side effects |
| Removed event | Tests checked only HTTP response | Checkout succeeding through commit | Outbox/event right type, payload, and count |
| CAPTURED to PENDING | Tests checked only request accepted | Provider confirms success | Payment state, ledger, and downstream workflow |

### 18.2. Reachability, Infection, and Propagation Analysis

For each mutant:

- Threshold: test must pass through pricing with subtotal right at threshold.
- Coupon: test must apply a coupon; without a discount, the mutant creates no difference.
- Authorization: test must create a case with only permission or only tenant match.
- Event: test must traverse the committed success branch and inspect the outbox or event contract.
- Payment state: test must receive provider success and assert post-processing state.

### 18.3. Creating Additional Tests

| Test ID | Scenario | Expected |
|---|---|---|
| CHECKOUT-MUT-01 | Subtotal right at free-shipping threshold | Shipping fee = 0 |
| CHECKOUT-MUT-02 | Valid coupon with specific discount | Payable total subtracts exact discount |
| CHECKOUT-MUT-03 | Authorized yet different tenant | Denied, no order leaked |
| CHECKOUT-MUT-04 | Same tenant yet lacks permission | Denied, no order leaked |
| CHECKOUT-MUT-05 | Checkout commits successfully | One OrderConfirmed event with accurate payload |
| CHECKOUT-MUT-06 | Provider confirms payment | Payment state = CAPTURED per contract |

### 18.4. Verifying Results

After adding tests:

1. Run all new tests on the original program.
2. Confirm independent expected results and accurate setup data.
3. Run each relevant mutant.
4. Verify mutants are killed by the intended assertions.
5. If a mutant still survives, re-check reachability, infection, and propagation.
6. Run regressions across checkout, refunds, event consumers, and access control.
7. Record mutation score alongside lists of equivalent and inconclusive mutants.

Do not record merely "score increased." Store which mutants were killed, which tests caught them, and which requirements are protected.

## 19. Verifying New Tests Are Truly Better

A new test does not automatically improve the oracle simply because it kills a mutant. Review tests against these criteria:

- Does a requirement or risk explain its purpose?
- Does the input trigger the mutant's difference?
- Does the expected result come from an independent source?
- Does the assertion check the exact modified attribute?
- Does the test check necessary side effects or state?
- Is the test stable and repeatable?
- Does the test avoid unnecessary coupling to implementation details?
- Does the test run at the right layer?
- Does the test distinguish product bugs from environmental issues?

### 19.1. Running on the Original Program

New tests must pass on the original program. If a test fails right away, inspect fixtures, expected results, and initial states.

### 19.2. Running on Mutants

Tests must fail on the mutant because of the faulty behavior the mutant represents. Failing due to timeouts, setup issues, or unrelated assertions does not count as a valuable kill.

### 19.3. Checking Neighboring Regressions

A new boundary test might catch a mutant while its fixture pollutes shared data. Run related tests and check test independence to avoid creating flaky tests.

## 20. Organizing Mutation Testing in the Development Workflow

Mutation testing can be slow when mutant counts are large. Apply it in layers:

- Run mutation on critical modules or functions while developing tests.
- Choose operators meaningful to the language and logic type.
- Run on changed areas or high-risk zones for fast feedback.
- Run broader suites on schedule or before release milestones.
- Save reports to compare across versions.

### 20.1. Choosing Meaningful Operators

Prioritize operators modeling realistic logic defects:

- Boundary comparisons.
- Boolean conditions.
- Arithmetic operators.
- Return values.
- Null/empty handling.
- Conditional branches.
- State assignments.
- Call removals on critical side effects.

Operators ill-suited to the language or domain produce many equivalent mutants and noisy reports.

### 20.2. Managing Execution Time

To control cost:

- Run mutation on critical modules first.
- Use evidence-backed test selection.
- Limit concurrency so environments are not overloaded.
- Cache build artifacts if supported by the tool.
- Monitor mutant timeouts and suite duration.
- Distinguish code changes from test changes in results.

Avoid overly narrow test selection when dependency maps are unreliable.

### 20.3. Storing Evidence

Each run should record:

- Program commit or version.
- Mutation tool version.
- Operator set and configuration.
- Executed test suite.
- Total mutants by status.
- Mutation score and calculation formula.
- Equivalent mutants with rationale.
- Surviving mutants and investigating owners.
- Related new or modified tests.

These records let teams compare runs without mistaking tool-config shifts for test-quality improvements.

## 21. Measuring Beyond Chasing Scores

Besides mutation score, track:

- Surviving mutants in high-risk zones.
- Proportion of surviving mutants classified with rationale.
- Mutants killed by new tests with targeted oracles.
- Reviewed equivalent mutants.
- Flaky or inconclusive tests.
- Time spent investigating a mutant.
- Real defects uncovered via added tests.
- Coverage of related requirements and invariants.

A team can inflate mutation scores by writing brittle assertions tightly coupled to implementation, without genuinely improving quality. Weigh stability, maintainability, and business value.

## 22. Common Mistakes

- **Assuming every surviving mutant means a missing test:** overlooks equivalent or unreachable mutants.
- **Adding inputs without strengthening oracles:** difference occurs yet tests still pass.
- **Strengthening assertions without triggering mutants:** tests never traverse the mutated condition.
- **Using mutant outputs as expected results:** legitimizes faulty behavior.
- **Checking only HTTP status:** misses corrupted data and side effects.
- **Copying production algorithms into oracles:** same bug persists in both.
- **Killing mutants via implementation details:** creates fragile tests.
- **Declaring equivalence because killing is hard:** fails to prove no distinguishing input exists.
- **Counting compile errors as killed:** offers no proof tests detected behavior.
- **Ignoring timeouts and flakiness:** yields unreliable mutation conclusions.
- **Chasing mutation score at all costs:** raises expenses without improving risk protection.
- **Failing to link mutants to requirements:** unclear what new tests protect.
- **Skipping regressions after editing tests:** risks breaking fixtures or sibling suites.

## 23. Oracle Review Checklist After a Surviving Mutant

| Group | Question |
|---|---|
| Mutant | Where do the original and mutated expressions differ? |
| Requirement | Which rule governs correct behavior? |
| Reachability | Do tests execute the mutant's location? |
| Infection | Do inputs make the original and mutant differ? |
| Propagation | Does the difference reach observable output or state? |
| Input | Are new boundaries, equivalence classes, decision tables, or state setups needed? |
| Oracle | Do assertions check the attribute corrupted by the mutant? |
| Side effects | Are events, ledgers, audits, or related data verified? |
| Independence | Are expected results derived independently of implementation? |
| Equivalence | Is there proof of equivalence within the valid domain? |
| Stability | Is the test repeatable and non-flaky? |
| Traceability | Does the new test link requirement, risk, and mutation ID? |
| Regression | Were related tests re-run? |
| Reporting | Are mutation score and mutant statuses computed per clear policy? |

## 24. Practical Workflow

When improving oracles from surviving mutants:

1. Run the test suite on the original program and confirm baseline passes.
2. Generate or read the mutation report for prioritized code areas.
3. Select surviving mutants tied to requirements and risks.
4. Read the diff and pinpoint exact altered behavior.
5. Consult requirements, business rules, and invariants.
6. Check reachability of existing tests.
7. Check whether inputs produce infection.
8. Check whether differences propagate to observable results.
9. Classify the cause of survival.
10. Design distinguishing inputs using equivalence partitioning, boundary values, decision tables, or state transitions.
11. Strengthen oracles to inspect outputs, state, invariants, or side effects per contract.
12. Compute expected results independently and record their source.
13. Run new tests on the original program and the mutant.
14. Verify the mutant is killed by meaningful assertions.
15. Review tests to avoid overfitting and flakiness.
16. Run related regressions.
17. Document equivalent or inconclusive mutants with evidence.
18. Update requirement-to-test traceability and mutation records.

Surviving mutants expose where a test suite fails to distinguish right from wrong behavior. To improve systematically, determine whether tests missed the code, inputs failed to trigger differences, differences did not propagate outward, or oracles failed to inspect the right attributes. When inputs, expected results, and evidence tie back to requirements and invariants, new tests guard meaningful behavior instead of merely chasing mutation scores.
