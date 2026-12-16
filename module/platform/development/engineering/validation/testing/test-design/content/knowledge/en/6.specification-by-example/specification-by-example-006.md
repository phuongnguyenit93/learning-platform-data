# Using Counterexamples to Find Rule Boundaries

A business rule is often stated in one short sentence, yet actual system behavior depends on many conditions: input data, current state, timing, user permissions, and interacting rules. Providing only one success example may verify the normal case while leaving the scope of the rule misunderstood.

A **counterexample** is a case deliberately chosen to challenge the current interpretation of a rule. It helps answer: what happens if just one condition changes, if data lies right on the boundary, if an assumption no longer holds, or if two rules interact? Counterexamples can reveal missing conditions, undocumented exceptions, or multiple interpretations that the business owner must clarify.

Within **VALIDATION_TESTING_TEST_DESIGN**, using counterexamples turns requirements into testable situations and discovers the boundaries of the described behavior. Teams do not look only for malformed input data. A case can be completely valid technically and still serve as a critical counterexample because it challenges a business assumption—for instance, an order whose total reaches the threshold when shipping fees are included, yet falls below the threshold when only item value is counted.

## 1. What Role Do Counterexamples Play?

A normal example illustrates conditions being met. A counterexample changes facts or context to check whether the conclusion still holds. Chosen deliberately, it helps the team uncover parts of a requirement not yet stated clearly enough.

For example, suppose the initial rule is:

> GOLD-tier customers can use the voucher when the order total is 500,000 VND or more.

A success example might be a GOLD customer with a 700,000 VND order where the voucher is applied. Yet that example leaves unanswered:

- Is an order of exactly 500,000 VND eligible?
- Is an order of 499,999 VND rejected?
- Is the shipping fee included in the threshold?
- Can PLATINUM customers use it?
- Is an expired or already-used voucher still valid?
- If the customer lacks the tier and the order is also below the threshold, which error message takes precedence?

Each question points toward a counterexample. Some answers can be deduced from confirmed wording; others require a business owner decision. Testers must not pick an answer unilaterally and treat it as the specification.

### 1.1. Distinguishing Positive Examples, Negative Examples, and Counterexamples

These concepts are closely related but serve different goals:

| Example Type | Objective | Example |
|---|---|---|
| Positive example | Shows conditions are met and expected behavior must occur | GOLD customer, 700,000 VND order, active and unused voucher |
| Negative example | Shows an invalid condition and expected behavior must be rejected | SILVER customer using a GOLD-only voucher |
| Counterexample | Challenges an interpretation or assumption to uncover rule limits or exceptions | Order with 480,000 VND item value and 30,000 VND shipping: which part counts toward the threshold? |
| Boundary example | Checks immediately below, at, and immediately above the edge | 499,999, 500,000, and 500,001 VND |
| Exception case | Verifies behavior specified to differ from the normal rule | Voucher extended specifically for a customer group under an approved policy |

A negative example can also act as a counterexample if it exposes a false assumption. However, not every invalid input is a useful counterexample. Passing a string into an integer field is a data-type check; passing a valid numeric value that exposes differing interpretations of a business threshold usually carries much higher counterexample value.

### 1.2. Counterexamples Do Not Invent New Rules

The purpose of a counterexample is to clarify unknowns. When an example shows that a requirement allows multiple interpretations, the proper output of analysis may be a question requiring confirmation rather than an inferred expected result.

For instance, the phrase "minimum order of 500,000 VND" could mean:

- Item subtotal before shipping fees.
- Total after discounts.
- Final payable total after taxes and fees.
- Value of eligible items only, excluding certain product categories.

If the document does not specify, the tester should present examples contrasting these interpretations so the business owner can choose the rule. Only after confirmation should each example become a test case with a fixed expected result.

## 2. Starting from a Testable Rule

Before creating counterexamples, rewrite the rule in terms of conditions and outcomes. The more concrete the business statement, the easier it is to see which cases make it pass or fail.

A rule can usually be decomposed into:

- **Subject:** who or what data is affected.
- **Conditions:** criteria that must be satisfied.
- **Action:** what the system is permitted or required to do.
- **Outcome:** expected output, state, and side effects.
- **Scope:** timing, roles, channels, data types, or applicable context.
- **Exceptions:** cases handled differently if specified.

For example, the voucher rule can be clarified as:

1. Voucher must be in **ACTIVE** status and not expired.
2. Customer must belong to **GOLD** or **PLATINUM** tier.
3. Account has not used the voucher yet.
4. Eligible item subtotal, calculated before shipping fees and after prior discounts, must be 500,000 VND or more.
5. When eligible, apply a 10% discount on the eligible item subtotal, capped at 100,000 VND.
6. Each account may use the voucher only once.

Once the rule is written clearly, positive examples and counterexamples can be derived by changing one condition at a time. Missing details such as rounding rules, exact expiration timestamp, or message priority should be logged separately as questions.

### 2.1. Separating Independent and Dependent Conditions

A multi-condition rule must be broken down. For the voucher example:

| Condition | Data or Source | Verification Question |
|---|---|---|
| Voucher status | Voucher configuration | Is the voucher ACTIVE, DRAFT, or EXPIRED? |
| Customer tier | Customer profile | Which tiers are allowed to use it? |
| Order value | Line items and pricing rules | Which value is compared against the threshold? |
| Usage history | Voucher redemption records | Has the account already used this voucher? |
| Expiration | Current timestamp and time zone | At the exact expiration moment, is the voucher still usable? |
| Discount amount | Percentage rate and maximum cap | When calculated discount exceeds the cap, which value applies? |

Conditions may be independent or interdependent. For example, final discount should not be calculated before determining which line items are eligible. Recognizing these dependencies helps choose the right order and combinations of counterexamples.

## 3. Creating Counterexamples by Varying One Condition at a Time

An effective technique is to start from a confirmed success example, then alter exactly one factor per example. This isolates which condition governs the outcome.

Suppose the baseline example is:

- Voucher is **ACTIVE**, unexpired, and unused by the account.
- Customer tier is **GOLD**.
- Eligible item subtotal is 700,000 VND.
- Shipping fee is 30,000 VND.
- Discount is 10%, capped at 100,000 VND.

Expected outcome: the voucher is applied and deducts 70,000 VND from the eligible item subtotal.

From this baseline, derive variants:

| Example ID | Change from Baseline | Question or Conclusion to Verify |
|---|---|---|
| EX-01 | Keep all conditions unchanged | Eligible baseline must be accepted |
| EX-02 | Change tier from GOLD to SILVER | Is an ineligible tier rejected? |
| EX-03 | Change voucher status from ACTIVE to DRAFT | Is an unpublished voucher rejected? |
| EX-04 | Change voucher to EXPIRED | Does the system block expired vouchers? |
| EX-05 | Account already redeemed the voucher | Is the single-use rule enforced? |
| EX-06 | Lower item subtotal to 499,999 VND | Is a below-threshold value rejected? |
| EX-07 | Set item subtotal to exactly 500,000 VND | Does "500,000 VND or more" include the exact threshold? |
| EX-08 | Raise item subtotal to 500,001 VND | Is a value immediately above the threshold accepted? |

Each example from EX-02 to EX-08 changes one main factor. If the system responds differently from the confirmed rule, the exact condition causing the discrepancy is clear. If the outcome is unspecified, the example gives the team a concrete question to resolve.

### 3.1. Why Vary One Factor First?

If one example changes customer tier, voucher status, and order subtotal all at once, a rejection does not reveal which condition caused that result. An initial counterexample should isolate causes to clarify each rule individually.

Once individual condition behavior is understood, combine multiple factors to test interactions, precedence rules, and multi-failure cases. Do not stop at single-factor variations when the domain involves important interactions.

## 4. Using Near-Boundary Values to Find Rule Limits

Words like "at least", "greater than", "no more than", "before", or "within" often conceal easily misread boundaries. Counterexamples verify whether the rule includes the boundary value itself.

For the condition item subtotal of 500,000 VND or more:

| Value | Position Relative to Boundary | Outcome per Confirmed Rule |
|---:|---|---|
| 499,999 VND | One unit below boundary | Reject |
| 500,000 VND | Exact boundary | Accept |
| 500,001 VND | One unit above boundary | Accept |

This triplet catches comparison bugs such as using `>` instead of `>=`. For floats, dates/times, or percentages, determine precision and units before picking near-boundary values.

### 4.1. Boundaries Are Not Just Numbers

Many kinds of boundaries exist to uncover:

- **Quantity boundaries:** minimum/maximum counts, character limits, file sizes.
- **Time boundaries:** before, exactly at, and after expiration; time zones; timeouts.
- **State boundaries:** transitioning from an allowed state to a prohibited state.
- **Permission boundaries:** a role with just enough authority vs. one lacking it.
- **Scope boundaries:** products inside vs. outside an eligible category.
- **Frequency boundaries:** last allowed usage vs. next rejected usage.
- **Resource boundaries:** exact stock available vs. one unit short.

For example, a voucher expires at 23:59:59 in a confirmed time zone. Check moments immediately before, exactly at, and immediately after that cutoff at the precision supported by the system. If the contract lists only an expiration date without a time or time zone, clarify that interpretation first.

### 4.2. Boundary Values and Precision

You cannot always add or subtract `1` as with integers. For currency, know the smallest stored unit and rounding rule. For timestamps, know whether precision is day, second, or millisecond. For rates, know how many decimal places are accepted.

If monetary values are stored as whole VND, 499,999, 500,000, and 500,001 VND have clear meaning. If the system supports multiple currencies with different minor units, choose boundary values per each currency's rules.

## 5. Using Counterexamples to Expose Hidden Assumptions

A requirement statement may omit conditions the author considers obvious. Counterexamples bring those assumptions into the open.

For vouchers, commonly overlooked assumptions include:

- Is the shipping fee added toward the threshold?
- Are already-discounted items counted in the eligible subtotal?
- Are free gifts or service fees included?
- How are multi-currency orders handled?
- If a customer's tier upgrades mid-session, does the new tier take effect immediately?
- Is the voucher evaluated when added to the cart or at checkout payment?
- Can two near-simultaneous requests using the same voucher both succeed?

Examples distinguishing threshold calculation bases:

| Example | Eligible Item Subtotal | Shipping Fee | Total Payable | Question |
|---|---:|---:|---:|---|
| CE-01 | 480,000 | 30,000 | 510,000 | Does it qualify if shipping is included? |
| CE-02 | 500,000 | 30,000 | 530,000 | Does it qualify if only item value counts? |
| CE-03 | 520,000 | 0 | 520,000 | Is behavior consistent when shipping is zero? |

Under the illustrative rules confirmed earlier, only eligible item subtotal is compared against the threshold, so CE-01 must be rejected. However, if the initial requirement only said "order total", CE-01 serves as a counterexample to clarify calculation scope; never assume the answer by default.

### 5.1. Counterexamples by Changing Context

Data inside the request is not all that can alter results. The same request may behave differently when context changes:

- The caller has a different role.
- The account is locked after sign-in.
- Limit configuration is updated.
- The voucher expires between adding to cart and checkout.
- Stock is consumed by another transaction.
- The system receives the same event multiple times.

These examples test assumptions about data-read timing, permissions, and consistency. Record exact timestamps and initial states so tests are reproducible.

## 6. Counterexamples for Condition Combinations and Precedence Rules

When an outcome depends on multiple conditions, testing each condition alone is insufficient. The team must check key combinations and determine what happens when multiple conditions fail together.

For the voucher, four main conditions are:

- Customer belongs to an eligible tier.
- Item subtotal meets the threshold.
- Voucher is active and unexpired.
- Account has not used the voucher.

The table below uses one valid case and several single-condition variations:

| Rule | R1 | R2 | R3 | R4 | R5 |
|---|---:|---:|---:|---:|---:|
| GOLD/PLATINUM tier | Yes | No | Yes | Yes | Yes |
| Subtotal meets threshold | Yes | Yes | No | Yes | Yes |
| Voucher active & unexpired | Yes | Yes | Yes | No | Yes |
| Unused by account | Yes | Yes | Yes | Yes | No |
| **Outcome** | Apply | Reject | Reject | Reject | Reject |

This table achieves single-condition coverage. It does not cover all possible combinations. With four Boolean conditions, there can be up to 16 combinations even before considering other states and values. The team must choose an appropriate coverage criterion: per-condition, pairwise, full combinatorial, or risk-based combinations.

### 6.1. When Multiple Conditions Fail Simultaneously

Consider a SILVER-tier customer, an order under 500,000 VND, and an expired voucher. The system must reject it, but the question is which response takes priority:

- Customer tier error?
- Order value error?
- Expired voucher error?
- Return all identifiable errors?

This concerns validation order or error aggregation. If business rules do not specify it, log it as an open question. Do not infer ordering from how the UI currently displays messages unless that UI behavior is an approved test basis.

### 6.2. Decision Tables and Combinatorial Counterexamples

Decision tables organize condition combinations into rules. Counterexamples select columns in the table to challenge each branch. Strategies include:

- Condition coverage: each condition is true at least once and false at least once.
- Pairwise coverage: pairs of values from any two conditions appear together.
- Full coverage: run all combinations when condition count is small and risk demands it.
- Risk-based coverage: pick combinations with severe impact or past defect history.

Do not claim full combinatorial coverage after testing just one happy path and a few negative cases. Explicitly state the chosen coverage criterion.

## 7. Counterexamples for State, Time, and Repeated Actions

A rule may hold true at one moment and cease to hold after a state transition. Counterexamples test behavior across an entity's lifecycle.

### 7.1. State

For vouchers, test these states:

- **DRAFT:** not yet published.
- **ACTIVE:** currently valid.
- **EXPIRED:** past expiration.
- **DISABLED:** deactivated by an admin action.
- **REDEEMED:** already used, if modeled at the voucher or redemption-record level.

Distinguish voucher state from per-account redemption state. Do not conflate the two entities. If a voucher is reusable across accounts, the voucher's own state may remain ACTIVE even though one specific account has already redeemed it.

### 7.2. Time

Create examples at three points in time:

1. Immediately before the start of validity.
2. Exactly at the start or expiration time.
3. Immediately after the boundary time.

Record the time zone, clock precision, and time source. If timing is evaluated server-side, never rely on the user's device clock as the expected-result basis. For asynchronous tasks, specify wait windows and when outcomes must become observable.

### 7.3. Retries and Concurrency

Important counterexamples include:

- Sending the exact same request twice with the same idempotency key.
- Sending the same key with a different payload.
- Two requests attempting to redeem the voucher nearly simultaneously.
- One request applying the voucher while an admin disables it.
- A transaction updating customer tier concurrently with a voucher application.

Expected outcomes must come from confirmed rules. For example, if each account may use a voucher only once, two concurrent requests must not produce two successful redemptions. Verify the response, redemption records, and side effects—not just each request's return code.

## 8. Turning Counterexamples into Executable Specifications

Counterexamples are useful only when others can understand and reproduce them. Document initial conditions, action, expected outcome, and rule source.

### 8.1. Given–When–Then Structure

A common format:

- **Given:** initial state and data.
- **When:** action performed.
- **Then:** observable outcome.

Success example:

~~~gherkin
Scenario: Eligible customer applies voucher
  Given the voucher is ACTIVE and unexpired
  And the customer has GOLD tier
  And the account has not used the voucher
  And the eligible item subtotal is 700000 VND
  When the customer applies the voucher
  Then the system accepts the voucher
  And the discount amount is 70000 VND
~~~

Boundary counterexample:

~~~gherkin
Scenario: Reject voucher when item subtotal is one unit below threshold
  Given the voucher is ACTIVE and unexpired
  And the customer has GOLD tier
  And the account has not used the voucher
  And the eligible item subtotal is 499999 VND
  When the customer applies the voucher
  Then the system rejects because the minimum threshold is not met
  And no voucher redemption is recorded
~~~

Shipping-fee counterexample:

~~~gherkin
Scenario: Shipping fee does not push an order over the threshold
  Given the voucher requires an eligible item subtotal of at least 500000 VND
  And the eligible item subtotal is 480000 VND
  And the shipping fee is 30000 VND
  When the customer applies the voucher
  Then the system rejects because eligible item subtotal is below threshold
~~~

These examples assume the threshold calculation rule has been confirmed. If unconfirmed, record them as business questions without locking Then into a final outcome.

### 8.2. Keep Examples Concise and Focused

A good example normally has one main goal. Avoid stuffing unrelated data into a scenario because it obscures which factor drives the result. Data tables can share cases that follow the same structure:

| Case | Tier | Item Subtotal | Voucher Status | Used | Expected |
|---|---|---:|---|---|---|
| V-01 | GOLD | 700,000 | ACTIVE | No | Apply |
| V-02 | SILVER | 700,000 | ACTIVE | No | Reject |
| V-03 | GOLD | 499,999 | ACTIVE | No | Reject |
| V-04 | GOLD | 500,000 | ACTIVE | No | Apply |
| V-05 | GOLD | 700,000 | EXPIRED | No | Reject |
| V-06 | GOLD | 700,000 | ACTIVE | Yes | Reject |

This table can serve as a dataset for parameterized tests. Ensure each row is independent and its preconditions can be reproduced cleanly.

## 9. Analyzing Counterexamples When Outcomes Differ from Expectations

When the system returns something unexpected, do not rush to log a defect. First identify what the counterexample actually challenged:

1. **Is the rule clear and confirmed?** If not, it may be a specification gap.
2. **Are data and preconditions accurate?** If wrong, fix the test setup.
3. **Are observed results trustworthy?** Verify the right environment, build version, and post-processing data.
4. **Does behavior violate a confirmed rule?** If yes, log a defect with evidence.
5. **Is there an exception or interacting rule not yet considered?** If so, add questions and examples.
6. **Is the test suite missing discriminating cases?** If so, add test cases to pinpoint scope.

For example, EX-07 with an item subtotal of exactly 500,000 VND is rejected. If requirements explicitly confirm "500,000 VND or more", and setup and environment are valid, this may be a comparison bug defect. If requirements only say "minimum order 500,000 VND" without defining item value vs. payable total, clarify first before classifying it as a defect.

### 9.1. Distinguishing Three Analysis Outcomes

| Analysis Outcome | Meaning | Next Action |
|---|---|---|
| Rule clear, system matches | Example confirms specified behavior | Keep example as a test case or regression test |
| Rule clear, system differs | Evidence of product non-conformance | Log defect linked to the test case/requirement |
| Rule unclear or conflicting | No reliable oracle exists yet | Raise question, record decision once confirmed, then update test |

This distinction prevents logging defects against unapproved expectations and improves requirements with every review cycle.

## 10. Counterexample Documentation Template

You can use this template in specification documents or test management tools:

| Field | Content |
|---|---|
| Example ID | Stable example identifier |
| Requirement ID | Source requirement or rule |
| Rule under test | Rule being challenged |
| Baseline example | Confirmed reference case |
| Changed factor | Factor varied in this example |
| Preconditions | Initial state and data |
| Action | Action performed |
| Expected result | Outcome per confirmed rule or question needing clarification |
| Observed result | Actual execution result |
| Side effects | Related data, state, and impacts |
| Risk | Consequence if rule is implemented incorrectly |
| Decision / Owner | Conclusion and rule approver |

When an example is being used to clarify requirements, mark its status as **NEEDS_CLARIFICATION** in the appropriate document or tool. Convert it into a test case with an official expected result only after owner confirmation. Do not substitute this example status for the project's formal test management lifecycle status unless established by convention.

## 11. Common Mistakes When Creating Counterexamples

| Common Mistake | Consequence | Improvement |
|---|---|---|
| Only success examples | Unknown where the rule stops applying | Create single-condition variants and near-boundary examples |
| Changing multiple factors at once | Cannot tell which factor caused the result | Start with examples changing one factor |
| Treating every malformed input as a business counterexample | Misses valid inputs that challenge rule interpretation | Derive counterexamples from assumptions, context, and business boundaries |
| Guessing outcomes for ambiguous requirements | Test oracles have no basis | Log questions and get confirmation before locking expected results |
| Ignoring state and time | Misses expiration, state-transition, and race-condition bugs | Create before, at, and after examples; test state and events |
| Checking only messages | Misses corrupted data or bad side effects | Verify responses, state, data, and side effects |
| Claiming full coverage from a few examples | Overstates test coverage | State exact coverage criterion: condition, pairwise, full, or risk-based |
| Not keeping links to requirements | Hard to update when rules change | Link Example ID to Requirement ID and Test Case ID |

## 12. Review Checklist Before Converting Examples to Test Cases

**Rules and Scope**
- Has the rule been written in verifiable condition-and-outcome form?
- Have subject, scope, timing, and applicable states been defined?
- Have confirmed facts been separated from assumptions and open questions?

**Counterexample Selection**
- Is there a baseline success example for comparison?
- Has each condition been varied individually to find limits?
- Have below-boundary, exact-boundary, and above-boundary cases been checked?
- Have null, missing data, states, permissions, timing, and side effects been considered?
- Have high-risk condition combinations been tested?

**Expected Results and Evidence**
- Are expected results grounded in confirmed requirements?
- Where multiple interpretations exist, is the example marked for clarification?
- Can responses, state, data, and side effects be verified?
- Is there a reliable way to reproduce preconditions and example data?

**Traceability and Coverage**
- Does every example have an ID and link to its source requirement?
- Has the example been converted into a test case with a clear objective?
- Is the stated coverage criterion accurate to actual scope?
- Are valuable counterexamples retained for regression runs when rules change?

## 13. Conclusion

Counterexamples help test teams discover a rule's limits by testing cases that alter conditions, context, state, or timing. Starting from a confirmed success example, vary one factor at a time, check near-boundary values, and then test important combinations. This approach exposes hidden assumptions, undocumented exceptions, and places where specifications admit multiple interpretations.

When each example is tied to a source requirement, data, action, expected result, and evidence, it becomes a clear, reusable test case. If a counterexample shows the rule is still unclear, the right output is a confirmed question before locking expected results. In doing so, the test suite stays aligned with agreed behavior and delivers meaningful coverage.
