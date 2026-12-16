# Reviewing Unrepresented Partitions, Boundaries, and Combinations

## Objective

A test suite can contain many test cases yet still miss critical behavioral regions. Common causes are tests focusing on popular flows, sampling multiple inputs from the same equivalence class, checking only one side of a boundary point, or testing conditions individually without considering their interactions. Conversely, a test suite can also bloat because many cases repeat the same behavior with different data that adds no defect-detection power.

Reviewing partitions, boundaries, and combinations answers three questions:

1. **Partitions:** does each group of inputs expecting the same handling have a suitable representative? Are valid and invalid classes separated accurately according to the rules?
2. **Boundaries:** are values just before, at, and just after thresholds tested? Are boundaries of individual conditions and boundaries formed by combining multiple conditions missed?
3. **Combinations:** are conditions that can interact represented at the necessary level? Are there pairs, triples, or precedence rules without tests?

Reviewing is more than counting tests. Tests must be compared against requirements, data models, decision tables, state transitions, and risks. A test counts as representative only when it actually traverses the condition under consideration and has assertions sensitive enough to detect broken behavior.

Within the scope of VALIDATION_TESTING_TEST_DESIGN, this lesson guides you through inventorying existing tests, building a coverage model, spotting unrepresented equivalence classes, checking boundary values, finding untested combinations, selecting suitable pairwise or combinatorial techniques, accounting for constraints, prioritizing by risk, removing redundant tests, and maintaining traceability. A running example uses checkout promotion rules to illustrate how to uncover gaps and simplify a test suite.

## 1. Reviewing Coverage Differs from Counting Tests

Test count does not tell you how well a suite covers behavior. A suite with 200 cases can still miss the value right at a threshold, whereas a smaller suite can effectively represent important classes and interactions.

### 1.1. Coverage Must Tie to a Model

Meaningful coverage must be based on an inspectable model, for example:

- Input equivalence partitions.
- Boundary values and transition points.
- Conditions and actions in a decision table.
- Valid and invalid states and transitions.
- Pairs or combinations of conditions.
- Risks and requirements needing protection.

Do not say "90% covered" without specifying 90% of which set, how it is calculated, and which tests supply the evidence.

### 1.2. Distinguishing Having a Test from Having a Representative

An equivalence partition is considered represented when:

- The test input genuinely belongs to that class.
- The test traverses the corresponding processing logic.
- The expected result verifies the exact behavior of the class.
- Assertions can detect a meaningful deviation.
- The test is not skipped or accidentally routed into a different branch.

For instance, testing values 100 and 101 does not prove the "values greater than 100" class is covered if both get normalized to 100 before entering the logic under test.

### 1.3. Distinguishing Coverage Gaps from Test Defects

A requirement may be untested because:

- No test case exists yet.
- A test exists, yet the data does not trigger the condition.
- A test exists, yet its assertions are too weak.
- The test is skipped or excluded from the pipeline.
- The test uses mocks that prevent the target logic from running.
- The test exists, yet its outcome cannot be traced back to the requirement.

Add new cases only when a true gap is identified. If an existing test fails to represent a class due to bad setup or assertions, fix that test.

## 2. Preparing Inputs for the Review

Good reviews start by gathering the right documents and evidence. Do not infer partitions, boundaries, or combinations solely from test names.

### 2.1. Sources to Cross-Check

- Current requirements and acceptance criteria.
- Business rules or policies.
- Schemas, data contracts, and validation rules.
- Decision tables or state models, if available.
- List of test cases and test data.
- Recent execution results, skip statuses, and flakiness.
- Risk register, incidents, or defect history.
- Technical constraints making certain combinations impossible.

### 2.2. Confirming Source Versions

Record versions or revisions of requirements, rules, and the test suite. If requirements changed while tests were not updated, the review may misjudge coverage.

### 2.3. Standardizing Terminology

Use the same names for conditions across requirements, decision tables, and test cases. For example, "VIP customer," "Gold tier," and "premium member" should not be treated as three distinct classes if they describe the same business value.

### 2.4. Recording Assumptions and Open Questions

If a rule does not specify whether a boundary value is inclusive or exclusive, log a question requiring confirmation from the product owner or rule owner. Do not pick an interpretation yourself and count coverage as if it were the contract.

## 3. Mapping Equivalence Partitions

Equivalence partitioning groups inputs expected to receive identical handling. Reviews must inspect both how classes are divided and which tests represent each class.

### 3.1. Separating Valid and Invalid Classes

For each input, list:

- Valid classes: data accepted and allowed to continue processing.
- Invalid classes: data rejected by rules.
- Special classes: values with distinct semantics, such as null, empty, default, unknown, or legacy.

Do not lump all rejected inputs into one class if they produce different error codes, states, or side effects.

### 3.2. Example Equivalence Partitions for Quantity

Assume checkout requires an integer quantity from 1 to 20:

| Class | Value range | Valid? | Suggested representative |
|---|---|---|---|
| EQ-01 | Less than 1 | No | 0 or -1 |
| EQ-02 | From 1 to 20 | Yes | 5 |
| EQ-03 | Greater than 20 | No | 21 |
| EQ-04 | Non-integer | No | 2.5 |
| EQ-05 | Null or missing | Per contract | null or field omitted |
| EQ-06 | Unparseable string | No | "many" |

Representatives in the table are examples. If null and field omitted have different semantics, they must be two separate classes.

### 3.3. Do Not Split Classes by Arbitrary Values

Two values belong to the same class when they pass through the same rules and expect the same kind of behavior. Do not divide into multiple classes merely because they differ numerically if the system treats them identically.

Conversely, do not merge values if:

- One value triggers a separate branch.
- One value creates a different side effect.
- One value is normalized differently.
- One value carries a distinct error code.
- One value goes through a different permission or policy check.

### 3.4. Reviewing Representation by Class

For each class, record:

- Representative Test ID.
- Specific input.
- Condition ensuring the input belongs to the class.
- Expected result.
- What the assertions verify.
- Latest run status.

If no Test ID is found, mark the class as unrepresented. If a Test ID exists yet does not prove the branch, mark it as needing verification.

### 3.5. Can One Test Represent Multiple Classes?

Yes, but only when each class is genuinely triggered and observed. A parameterized test with multiple datasets can represent multiple classes. A single test sending only one input cannot automatically represent multiple classes merely because its assertion is generic.

### 3.6. Subclasses and Partition Refinement

During review, a broad class may need to be split when new rules emerge. For example, "invalid coupon" could consist of:

- Non-existent coupon.
- Expired coupon.
- Coupon not yet valid.
- Coupon with exhausted usage limit.
- Coupon inapplicable to current products.

If these cases have distinct error codes or behaviors, keep them as separate classes. After splitting classes, update the coverage model and re-check representative tests.

## 4. Reviewing Boundary Values

Defects often cluster at transition points from one behavior to another. Reviews must inspect both single-threshold boundaries and boundaries arising from multiple conditions.

### 4.1. Three Basic Points Around a Threshold

For threshold T, check:

- T minus 1 valid unit of the data domain.
- T.
- T plus 1 valid unit of the data domain.

The unit depends on the data type. For integers it may be 1; for currency it may be 0.01; for timestamps it may be one tick or one second per contract precision.

### 4.2. Promotion Threshold Example

Suppose a coupon gives a 10% discount when the subtotal reaches at least 500,000 VND:

| Test | Subtotal | Expected |
|---|---:|---|
| BND-01 | 499,999 | Coupon not applied |
| BND-02 | 500,000 | 10% discount applied |
| BND-03 | 500,001 | 10% discount applied |

These three tests check an inclusive threshold at 500,000. If the rule were strictly greater than 500,000, the expectation right at the threshold would change.

### 4.3. Checking Both Sides of a Boundary

Testing only at T is insufficient. A comparison bug using `>` instead of `>=` can be caught at T, yet errors below or above may require the two adjacent tests. Checking all three points helps catch:

- Thresholds shifted by one unit.
- Wrong comparison operators.
- Rounding before comparison.
- Incorrect unit conversions.
- Inverted conditions.

### 4.4. Data Domain Boundaries

Beyond business thresholds, check:

- Supported min/max.
- Zero and negative numbers.
- Empty and null.
- Minimum/maximum string length.
- Payload size.
- Start/end dates of a period.
- Timestamps just before/at/after expiry.
- Maximum data type values or storage limits.

Not every domain has T - 1 or T + 1 in an arithmetic sense. For dates, timezones, and precision, pick adjacent values according to real semantics.

### 4.5. Open and Closed Boundaries

Distinguish:

- Closed interval: min <= x <= max.
- Open interval: min < x < max.
- Half-open interval: min <= x < max or min < x <= max.

Tests must prove operators at both ends. If a rule uses a time window, define timezone, inclusivity/exclusivity, and timestamp precision.

### 4.6. Boundaries After Normalization

If the system rounds, trims, normalizes, or converts units before checking, identify which stage the boundary applies to:

1. Raw value received from caller.
2. Parsed value.
3. Normalized value.
4. Value used in the business rule.

For example, 499,999 VND might be rounded to 500,000 before checking the coupon. Tests must follow the contract specifying this order.

## 5. Reviewing Time and Date Boundaries

Time has many easily overlooked boundary points because it depends on timezones, precision, and calendars.

### 5.1. Expiration and Validity Windows

For a coupon expiring at time E, clarify the rule:

- Valid when now < E?
- Valid when now <= E?
- Expires at the start of day E or at exact timestamp E?

Check just before E, right at E, and just after E. Use a controllable clock so tests are reproducible.

### 5.2. Timezone and Daylight Saving

If a rule uses local dates, tests need to establish the business timezone. If using UTC timestamps, do not compare directly against unconverted local time.

Check day rollovers, month-ends, leap years, and daylight saving transitions if the applicable timezone follows those rules.

### 5.3. Month-End Dates and Leap Years

Example subscription renewing on day 31:

- Month with 31 days.
- Month with 30 days.
- February in a non-leap year.
- February in a leap year.

Expected dates must follow the contract: shift to the last day of the month, move to the 1st of the next month, or follow another rule.

### 5.4. Overlapping Time Intervals

If two time intervals can overlap, test these cases:

- One ends at the exact moment the other starts.
- Overlap by one smallest time unit.
- One interval fully contains the other.
- Two identical intervals.
- Two disjoint intervals right next to each other's boundary.

These are relational boundaries, not just single-value boundaries.

## 6. Reviewing Condition Combinations

A rule often depends on multiple conditions. Testing each condition separately does not prove the system handles them properly when they occur together.

### 6.1. Identifying Factors and Values

A factor is an input condition or state that can vary. Values are the settings or classes of that factor.

Example checkout:

- Membership tier: Standard, Gold.
- Subtotal: below threshold, at/above threshold.
- Coupon: none, valid, invalid.
- Delivery region: inner-city, suburban.

The Cartesian product of factors can generate many combinations. With 2 x 2 x 3 x 2 values, there are 24 raw combinations.

### 6.2. Not Every Combination Is Valid

Some combinations cannot occur or are blocked by earlier validation. For example, a Gold-only coupon cannot be valid for a Standard member. Document constraints explicitly so impossible combinations are not counted as missing coverage.

### 6.3. Combinations Can Alter Expected Results

For example, a valid coupon that applies only to Gold. If tested separately:

- Gold with a valid coupon.
- Standard with no coupon.

then Standard submitting a Gold-only coupon has not been checked as rejected.

Tests must represent the interaction between member tier and coupon eligibility.

### 6.4. Two-Way and Multi-Way Interactions

- **Pairwise:** every pair of values between any two factors appears at least once.
- **3-way:** every triple of values across any three factors appears.
- **N-way:** covers combinations up to the selected dimensionality.
- **Exhaustive:** tests all valid combinations.

Pairwise usually reduces case counts significantly, yet does not guarantee detecting defects that appear only when three or more conditions combine simultaneously.

### 6.5. Choosing Interaction Strength by Risk

Use pairwise for factors with common interactions and moderate risk. Increase to 3-way or exhaustive for:

- Payment and monetary rules.
- Authorization combining tenant/resource/action.
- State transitions with side effects.
- Precedence or override conditions.
- Rules with a defect history caused by multi-way interactions.
- Combinations that could cause data loss or compliance violations.

## 7. Using Decision Tables to Spot Missing Combinations

Decision tables express conditions and actions. They are useful when expected results depend on combinations of conditions or precedence rules.

### 7.1. Promotion Rule Example

Assume:

- Only valid coupons can be applied.
- Gold-only coupons require Gold membership.
- Subtotal must reach 500,000 VND.
- Gold gets an additional 5% discount if the coupon was accepted.

An abbreviated table:

| Condition/Action | R1 | R2 | R3 | R4 | R5 |
|---|---|---|---|---|---|
| Valid coupon | Yes | Yes | Yes | No | Yes |
| Gold-only coupon | No | Yes | Yes | No | Yes |
| Gold member | No | No | Yes | Yes | Yes |
| Subtotal reaches threshold | Yes | Yes | Yes | Yes | No |
| Apply coupon | Yes | No | Yes | No | No |
| Apply Gold bonus | No | No | Yes | No | No |

R2 checks a Gold-only coupon with a Standard member. R3 checks the interaction of Gold, coupon, and threshold. R5 checks the business boundary when subtotal falls short.

Actual tables must include all rules and actions, not just illustrative columns.

### 7.2. Each Rule Needs a Representative Test

If two columns share identical conditions and actions, they may be duplicate rules or missing a condition. If a column has no test, that is a gap. If a column cannot occur, record the constraint and reason.

### 7.3. Checking Precedence Conditions

When multiple rules match simultaneously, clarify:

- Which rule has higher priority?
- Do discounts stack?
- Is the largest discount chosen?
- Are they mutually exclusive?
- Is there a maximum discount cap?

Testing each rule individually does not prove arbitration when multiple rules qualify together.

### 7.4. Decision Tables and Test Traceability

Assign IDs to each rule, e.g., PROMO-R1. Attach rule IDs to test cases and record the exact conditions the test activates. This enables quick reviews to spot unrepresented rules.

## 8. Pairwise Testing: Usage and Limitations

Pairwise testing creates a test set so that every pair of values from any two factors appears at least once, within declared constraints.

### 8.1. When Is Pairwise Useful?

- There are many factors, each with a few values.
- Most defects are expected from two-way interactions.
- Exhaustive testing is too expensive.
- Valid constraints can be specified.

### 8.2. Factor Example

| Factor | Values |
|---|---|
| Member | Standard, Gold |
| Coupon | None, Valid, Invalid |
| Subtotal | Below, AtOrAbove |
| Region | Local, Remote |

There are 24 raw combinations. A pairwise suite can be significantly smaller, though exact case count depends on the algorithm and constraints.

### 8.3. Pairwise Does Not Replace Boundaries

If Subtotal only has two values—Below and AtOrAbove—pairwise does not automatically ensure testing 499,999, 500,000, and 500,001. Boundary values must be included in the value set before generating combinations or tested separately.

### 8.4. Pairwise Does Not Guarantee Rule Coverage

A pair may appear, yet the test does not assert the right action. Combination coverage must be paired with expected results. Never mark something as covered merely because data appears in a test.

### 8.5. Verifying Tool-Generated Pairwise Output

When using a generator tool:

- Verify all factors/values were entered.
- Verify constraints.
- Verify every valid pair is present.
- Verify expected results for each case.
- Save the seed, version, and tool configuration.
- Add manual tests for high-risk or multi-way rules.

Combinatorial generators do not know business rules unless the designer models them.

## 9. Constraints and Impossible Combinations

Constraints reduce combination counts, yet can cause coverage gaps if written incorrectly.

### 9.1. Distinguishing Impossible from Invalid

- **Impossible combination:** the system cannot produce that state per the model, such as a subscription not yet created already having a renewal event in the same aggregate.
- **Invalid input combination:** the caller can send that combination, yet the system must reject it.

Do not exclude invalid inputs from tests just because they are invalid. Rejecting them is the exact behavior needing verification.

### 9.2. Documenting Constraints with Rationale

Each constraint should include:

- Condition expression.
- Source requirement or model.
- Reason why the combination cannot happen.
- How to verify the constraint remains accurate.

Do not use constraints simply to shrink case counts for convenience without business evidence.

### 9.3. State-Dependent Constraints

A combination may be invalid in the current state yet valid in another state. For example, a refund action is only valid after capture. Model state as a factor or design separate transition tests.

### 9.4. Checking for Overly Broad Constraints

If a constraint accidentally excludes all cases with a Standard member and a Gold-only coupon, tests will never verify that the system rejects the invalid combination. This is a severe modeling mistake.

## 10. Finding Gaps Across Partitions, Boundaries, and Combinations

These three techniques complement each other. Reviews must inspect their intersections, not just each list independently.

### 10.1. Which Class Does the Boundary Belong To?

A threshold value can belong to the valid or invalid class depending on the operator. If a test suite represents both classes yet fails to test the exact class-transition value, the boundary is still missing.

### 10.2. Does the Boundary Interact with Other Factors?

For example, subtotal just meets the threshold, coupon just expired, and member is Gold. Each element has individual tests, yet their combination can expose a wrong check order:

- Is coupon expiry checked before eligibility?
- Is the member bonus applied before or after the coupon?
- Is the threshold calculated on subtotal before or after discount?

### 10.3. Building a Coverage Map

For each requirement, create columns:

- Partition ID.
- Boundary ID.
- Decision rule ID.
- Factor/pair ID.
- Risk ID.
- Test ID.
- Assertion/evidence.

Mark statuses Covered, Partial, Missing, Invalid, or N/A. Every N/A needs a reason.

### 10.4. Identifying Partial Coverage

A test can pass through a condition without checking the action. For example, a test creating an order with a coupon that only asserts a 201 response without checking the discount. In that case, the partition may be triggered, yet the pricing rule remains unverified.

### 10.5. Checking Processing Order

If multiple conditions fail at once, the system may return the first error according to validation order. Tests need to check whether the contract defines error precedence. If it does, test combinations to verify order. If not, do not assert one specific error when multiple errors are valid.

## 11. Evaluating Redundant Tests and Removal Candidates

Reviewing does not just find omissions. Duplicate tests slow down the suite, hinder readability, and increase maintenance costs.

### 11.1. When Can Two Tests Be Redundant?

Two tests may be redundant if they share:

- The same equivalence class.
- The same rule branch and expected behavior.
- The same boundary already better represented.
- The same assertions without adding new risk coverage.
- Differences only in IDs or data that do not affect behavior.

Different inputs do not mean different coverage.

### 11.2. Do Not Remove Tests Merely for Sharing the Same Outcome

Two tests both returning 400 may protect two different error classes. For instance, an expired coupon and a non-existent coupon may require distinct error codes, audits, or telemetry.

Keep separate when requirements, risks, states, side effects, or error contracts differ.

### 11.3. Subsumption

Test A subsumes test B if A verifies everything B intends to protect under the same conditions with assertions at least as strong. Remove B only with evidence of subsumption, never by intuition.

### 11.4. Reducing Tests While Retaining Data

Multiple cases in the same class can be merged into a parameterized test. Each dataset still needs its own ID, expected result, and traceability. Do not merge in a way that obscures which dataset failed.

### 11.5. Balancing Cost and Reliability

A slow test protecting a high risk can be worth keeping. A fast test that is flaky and lacks assertions has low value and should be fixed or removed. Reviews should weigh signal quality, runtime, flakiness, and maintenance cost.

## 12. Prioritizing Gaps by Risk

Not every gap needs immediate addition. Prioritize by impact if the bug occurs, likelihood of occurrence, and detectability.

### 12.1. Evaluation Factors

- Business damage severity.
- Number of users or transactions affected.
- Likelihood due to complexity or defect history.
- Detectability via production monitoring.
- Recoverability or rollback capability.
- Sensitivity regarding money, data, permissions, and compliance.

### 12.2. Priority Matrix

| Gap | Impact | Likelihood | Suggested priority |
|---|---|---|---|
| Misapplied coupon causing excessive discount | High | Medium | High |
| Tooltip boundary shifted by 1 px | Low | Low | Low |
| Two concurrent requests using same promo code | High | Medium | High |
| Slight color mismatch on rare status | Low | Medium | Low |
| Cross-tenant order access by another user | Very high | Low to medium | High |

### 12.3. Risk Can Raise Required Coverage Depth

A pair of conditions normally needing only pairwise may require explicit testing of every combination and state if that pair involves authorization and tenant isolation. Risk can demand 3-way or exhaustive checks in a small domain.

### 12.4. Using Defect History

Past bugs are strong evidence for prioritization. If an old defect involved coupon expiry right at midnight, regression tests must preserve timestamps right at the boundary and in the real timezone.

## 13. Running Example: Reviewing Tests for Checkout Coupons

Suppose the system has these rules:

- Coupons can be absent, valid, or expired.
- Some coupons are Gold-only.
- Subtotal must reach 500,000 VND to receive a discount.
- Gold members receive an extra 5% bonus.
- Total discount cannot exceed 30% of subtotal.
- Negative discounts or negative payment totals must never be generated.

These rules are illustrative assumptions; actual projects must use confirmed policies.

### 13.1. Partition Map

| Factor | Partition | Representative value |
|---|---|---|
| Coupon status | None | None |
| Coupon status | Valid | Valid |
| Coupon status | Expired | Expired |
| Coupon status | Non-existent | Unknown |
| Coupon scope | General | General |
| Coupon scope | Gold-only | GoldOnly |
| Member tier | Standard | Standard |
| Member tier | Gold | Gold |
| Subtotal | Below threshold | 499,999 |
| Subtotal | At threshold | 500,000 |
| Subtotal | Above threshold | 500,001 |

### 13.2. Reviewing Subtotal Boundaries

| ID | Subtotal | Valid coupon | Expected |
|---|---:|---|---|
| CPN-B01 | 499,999 | Yes | No threshold discount |
| CPN-B02 | 500,000 | Yes | Eligible for coupon evaluation |
| CPN-B03 | 500,001 | Yes | Eligible for coupon evaluation |

If the threshold is evaluated on subtotal after discount, add tests defining calculation order. If evaluated before discount, state so clearly in expected results.

### 13.3. Reviewing Member and Coupon Scope Interaction

| ID | Member | Coupon scope | Expected |
|---|---|---|---|
| CPN-I01 | Standard | General | Coupon may apply if other conditions pass |
| CPN-I02 | Gold | General | Coupon and Gold bonus per rule |
| CPN-I03 | Standard | GoldOnly | Reject Gold-only coupon |
| CPN-I04 | Gold | GoldOnly | Coupon eligible if still valid |

If the suite only has I01 and I04, it has not explicitly verified that a Standard member using a Gold-only coupon is rejected.

### 13.4. Reviewing Expiry and Threshold Interaction

An expired coupon must not be accepted merely because the subtotal meets the threshold. Combine tests for:

- Subtotal below threshold with expired coupon.
- Subtotal at threshold with expired coupon.
- Subtotal above threshold with expired coupon.

If expected results match and there are no differing side effects, pick risk-based representatives instead of keeping every combination. Still, verify that the threshold does not accidentally alter expiry handling.

### 13.5. Reviewing the Discount Cap

If coupon discount plus Gold bonus exceeds 30%, test:

- Total discount below cap.
- Total discount right at cap.
- Total discount exceeding cap by one smallest unit.
- Input values that could yield negative discount or total <= zero.

This is a computational boundary and multi-rule interaction. Testing coupon and Gold bonus separately does not prove the cap is enforced properly.

### 13.6. High-Priority Gaps

Cases to prioritize if missing:

- Standard member using a Gold-only coupon.
- Coupon expiring at the exact expiration timestamp.
- Subtotal exactly 500,000.
- Coupon plus Gold bonus hitting and exceeding the 30% cap.
- Two concurrent checkouts redeeming the same limited-use coupon.
- Retrying with the same idempotency key does not apply the discount twice.

## 14. Detecting Low-Sensitivity Tests with Mutation or Fault Thinking

A test can pass through partitions and boundaries yet fail to detect bugs with its assertions. Imagine a small change that breaks a rule.

### 14.1. Mental Mutants

Examples:

- Changing `>=` to `>` at the threshold.
- Changing Gold-only to General.
- Removing the coupon expiry check.
- Changing the 30% cap to 35%.
- Removing the tenant condition.
- Rounding before rather than after computing discount.

Ask: which existing test would fail if that change appeared?

### 14.2. Not Every Review Requires Running a Mutation Tool

Fault thinking works in manual reviews. Automated mutation testing suits critical rules where code/tools support it. Do not turn every mutant into a new test if an existing test already kills the mutant.

### 14.3. Assertions Must Verify the Right Outcome

If a test only asserts status 200, a mutant that miscalculates the total can still pass. Add assertions for amounts, discount breakdown, or related invariants.

### 14.4. Distinguishing Equivalent Mutants

A code change that does not alter behavior creates an equivalent mutant. Do not consider a test suite weak merely because it fails to detect a mutant unobservable across the contract under test.

## 15. Layered Review Process

Conducting reviews sequentially helps avoid omissions and preserves the rationale behind each decision.

### 15.1. Step 1: Identify Requirements and Rules

Select a clearly scoped group of behaviors. Record ID, version, actor, conditions, and expected outcomes.

### 15.2. Step 2: List Partitions

Separate valid, invalid, and special classes. Identify which classes have distinct semantics.

### 15.3. Step 3: Map Existing Tests

For each class, find Test ID, input, setup, and assertions. Do not count tests solely by name.

### 15.4. Step 4: Review Boundaries

List min/max, thresholds, expiries, lengths, sizes, and transition points. Check before/at/after each meaningful boundary.

### 15.5. Step 5: Build Decision Table

List conditions, actions, rules, and priorities. Find rules with no tests or tests that only check conditions without checking actions.

### 15.6. Step 6: Build Factor Model

Select factors that can interact. Record values and constraints with source explanations.

### 15.7. Step 7: Select Interaction Strength

Pick pairwise, 3-way, or exhaustive based on risk. Do not treat pairwise as a guarantee for all multi-way bugs.

### 15.8. Step 8: Evaluate Redundant Tests

Inspect each test's partition, rule, boundary, and assertions. Merge into parameterized data when appropriate, while retaining cases with distinct risks or expected behaviors.

### 15.9. Step 9: Prioritize Gaps

Rank by impact, likelihood, detectability, and defect history. Add tests for high risks first.

### 15.10. Step 10: Verify and Trace

Run tests, save results, attach requirement/rule/risk IDs, and update the coverage map. Every Missing, Partial, and N/A must have a rationale or follow-up action.

## 16. Coverage Map Template

Use a unified table so reviewers can see the connection between the model and tests.

| Requirement | Partition | Boundary | Rule/Combination | Test ID | Assertion | Coverage |
|---|---|---|---|---|---|---|
| REQ-PRICE-01 | Subtotal below | 499,999 | Coupon threshold | CPN-B01 | No discount | Covered |
| REQ-PRICE-01 | At threshold | 500,000 | Coupon threshold | CPN-B02 | Discount evaluated | Covered |
| REQ-COUPON-02 | Standard | — | Gold-only coupon | — | — | Missing |
| REQ-COUPON-02 | Gold | — | Gold-only coupon | CPN-I04 | Coupon valid | Covered |
| REQ-PRICE-03 | Gold + coupon | Cap boundary | Discount cap | — | Final discount <= 30% | Missing |

Statuses to use:

- **Covered:** a running test exists with sufficient assertions to prove it.
- **Partial:** the test triggers the condition yet lacks assertions or checks only part of the rule.
- **Missing:** no representative test exists yet.
- **Invalid:** a test exists yet setup, execution, or assertions are invalid.
- **N/A:** combination cannot happen or is out of scope, with justification.

## 17. Gap Record and Test Proposal Template

~~~text
Gap ID:
Requirement / Rule ID:
Risk:

Missing partition / boundary / combination:
Current representative tests:
Why current tests are insufficient:
Constraint or assumption:

Proposed input and precondition:
Entry point:
Expected result:
Primary assertion:
Secondary side-effect assertions:

Priority:
Owner:
Evidence after implementation:
Status:
~~~

This template distinguishes a well-grounded gap from a test proposal based solely on intuition.

## 18. Reviewing Traceability and Assertion Quality

A row in a coverage map is insufficient if it does not prove the execution path and result.

### 18.1. Bidirectional Traceability

- Which test cases do requirements/rules lead to?
- Which requirements/rules does a test case protect?
- If a test is deleted, what coverage is lost?
- If a requirement changes, which tests need review?

### 18.2. Verifying Tests Are Executed

Confirm tests:

- Are discovered by the test runner.
- Are not skipped due to tags or environment.
- Are not quarantined without a plan.
- Run on the appropriate pipeline.
- Have traceable results and logs.

Tests sitting in the repository without running should not be counted as full operational coverage.

### 18.3. Reviewing Assertions

Assertions must verify values, states, or side effects relevant to the rule. Asserting merely no exception or success status may not suffice.

### 18.4. Reviewing Test Data

Ensure data is not altered by fixture defaults, factories, or normalization before reaching the target logic. Record actual boundary inputs when verification is needed.

### 18.5. Reviewing Test Doubles

If a mock replaces the component containing the rule under review, the test does not prove that rule. Choose another test level or use the real implementation of the component needing verification.

## 19. Anti-Patterns in Coverage Reviews

| Anti-pattern | Risk | Remedy |
|---|---|---|
| Counting tests instead of modeling coverage | Many tests yet missing rules | Map by partition, boundary, and combination |
| Marking covered by test name | Test may not trigger the condition | Inspect inputs, setup, and assertions |
| Grouping all invalid inputs into one class | Misses distinct error behaviors | Split by semantics and side effects |
| Testing only at threshold value | Misses off-by-one bugs | Test before/at/after boundaries |
| Testing each factor individually | Misses interaction defects | Decision tables and pairwise/3-way |
| Using pairwise for all risks | Misses 3-way and higher defects | Increase strength based on risk |
| Excluding invalid combinations from suite | Fails to test rejection of bad input | Distinguish impossible from invalid |
| Unsourced constraints | Accidentally excludes critical combinations | Record rule and rationale |
| Keeping every data-variant test | Large suite with low signal | Evaluate class, rule, and assertions |
| Deleting tests sharing expected results | May lose coverage of another rule | Check subsumption and traceability |
| Asserting only status code | Misses wrong values or side effects | Assert business outcomes |
| Counting skipped tests as covered | No execution evidence | Report execution coverage separately |
| Changing tests to match implementation | Legalizes bugs | Cross-check requirements first |

## 20. Review Checklist

- [ ] Requirements and business rules have clear versions/owners.
- [ ] Inputs are partitioned into valid, invalid, and special classes.
- [ ] Each class has a representative test or N/A rationale.
- [ ] Actual inputs are confirmed to belong to the right class.
- [ ] Test assertions verify expected behavior of the class.
- [ ] Broad classes are split when semantics or error behaviors differ.
- [ ] Min/max, thresholds, and expiries are identified.
- [ ] Tests exist just before, at, and just after relevant boundaries.
- [ ] Precision, rounding, timezone, and normalization are considered.
- [ ] Decision rules and actions have IDs or traceability.
- [ ] Precedence and stacking rules are verified.
- [ ] Interacting factors are listed.
- [ ] Constraints have sources and distinguish impossible from invalid.
- [ ] Pairwise/3-way/exhaustive is chosen based on risk.
- [ ] Pairwise is not used in place of boundary testing.
- [ ] Combination coverage includes expected results and assertions.
- [ ] Tests exist for combinations with prior defects or high impact.
- [ ] Redundant tests are evaluated via subsumption.
- [ ] Parameterized tests preserve traceability per dataset.
- [ ] Tests are executed and not left skipped/quarantined out of control.
- [ ] Mocks/fakes do not replace the logic under verification.
- [ ] Coverage map uses Covered, Partial, Missing, Invalid, or N/A statuses.
- [ ] Every gap has a risk, owner, and test proposal.
- [ ] Review findings link to requirements and test IDs.

A good review does not aim for the largest number of tests. It pinpoints which classes lack representation, which boundaries go untested, and which interactions can alter outcomes. When a coverage map connects real inputs, expected results, assertions, and risks, the team can add just the needed tests, remove redundant ones with justification, and keep the suite small enough to run, understand, and maintain.
