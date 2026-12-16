# Using Counterexamples or Varying One Factor to Investigate Behavior

When a business rule appears simple yet the system processes it differently from prediction, testers need ways to pinpoint which condition alters the outcome. Two useful techniques are **finding counterexamples** and **one-factor-at-a-time (OFAT)**. A counterexample refutes a hypothesis with a concrete case that fails to satisfy the rule. OFAT isolates the effect of a single variable by keeping other conditions stable and changing only one factor.

These two techniques fit exploratory testing and behavioral investigation: testers observe the system, form hypotheses, pick targeted data, run experiments, and adjust hypotheses based on evidence. They also complement structured test design techniques such as equivalence partitioning, boundary values, decision tables, and state transition testing.

In **VALIDATION_TESTING_TEST_DESIGN**, the goal is turning requirements and business rules into test cases with clear inputs, expected results, and traceability. This article presents how to use counterexamples and OFAT to investigate behavior, how to create a reproducible test from an exploratory finding, and how to avoid wrong conclusions when multiple factors interact.

## 1. Two techniques and their purposes

| Technique | How it works | Primary question | Expected output |
|---|---|---|---|
| Counterexample | Find an input, state, or event sequence that makes a hypothesis no longer hold | Is there a concrete case violating this rule or invariant? | A case refuting the hypothesis, with evidence and reproduction conditions |
| One-factor-at-a-time (OFAT) | Keep a baseline and change exactly one factor per run | Which factor causes the outcome to change? | Understanding the individual effect of a factor within a fixed context |

A counterexample typically starts from a clearly scoped assertion, such as "total refunded amount never exceeds total charged amount." Just one valid case where total refunded exceeds charged amount suffices to refute that assertion. OFAT typically starts from a well-understood baseline case, then changes one factor such as customer type, amount, role, or state to observe differences.

The two techniques do not replace each other. OFAT helps narrow down influential factors; counterexamples test whether a hypothesis or invariant holds against concrete cases. An investigation sequence can use both: vary one factor at a time to locate the anomalous region, then minimize the failing case into a minimal counterexample.

## 2. Starting with a testable hypothesis

A good hypothesis describes conditions and expected behavior clearly enough to be confirmed or refuted. Avoid vague statements like "the system calculates money correctly" or "permissions work properly."

Examples:

- "With the same cart and policy, only members receive a 10% discount when item subtotal reaches at least 500,000 VND."
- "Cumulative refunded amount for a transaction never exceeds the successfully captured amount."
- "An already-approved request cannot be approved a second time with the same decision."
- "When quantity increases from 1 to 2 and unit price stays unchanged, the line-item subtotal doubles before other discounts apply."

Each hypothesis should specify:

1. **Scope:** which feature, transaction type, actor, or state is examined?
2. **Conditions:** which data, preconditions, and history must hold?
3. **Expected behavior:** how must the system accept, reject, calculate, or transition state?
4. **Exceptions:** are there conditions where the rule does not apply?
5. **Evidence:** which responses, stored data, states, events, or side effects are observed?

The more concrete the hypothesis, the easier it is for the test to have an expected result. If requirements are not clear enough to determine outcomes, note it for clarification rather than picking a convenient result.

## 3. Finding counterexamples to test rules

A counterexample is a concrete case showing a general claim is false within its stated scope. If the hypothesis is "every refund transaction has a refund amount no greater than the captured amount," a counterexample must be a transaction meeting input conditions whose cumulative refunded amount exceeds the captured amount.

### 3.1. Steps to find a counterexample

1. Write the rule as a testable assertion.
2. Identify the data domain, states, and preconditions where the assertion applies.
3. Look for scenarios likely to break the rule: boundary values, duplicate data, event ordering, different actors, or concurrent operations.
4. Run and observe both primary results and side effects.
5. If a discrepancy appears, preserve necessary inputs, history, environment, and evidence.
6. Minimize the case to strip unnecessary factors while preserving the failure.
7. Compare against requirements to determine whether it is a product defect, wrong assumption, or unspecified rule.

### 3.2. Example: refund amount limit

Suppose the rule specifies total refunds on a transaction cannot exceed the successfully captured amount. A transaction captured 100,000 VND. The customer was already refunded 70,000 VND; a request to refund another 40,000 VND is submitted next.

| Attribute | Value |
|---|---:|
| Successfully captured amount | 100,000 VND |
| Total refunded before new request | 70,000 VND |
| Newly requested refund amount | 40,000 VND |
| Total refunded if accepted | 110,000 VND |

If the system accepts the new request and records a total refund of 110,000 VND, this case is a counterexample to the invariant "total refunds do not exceed captured amount." The test must verify the response, stored total refund in the system, request status, and transaction sent to the payment provider. Checking only a UI error or success message is insufficient.

The regression test after confirming the defect can be specified as follows:

| Field | Content |
|---|---|
| Test ID | REFUND-LIMIT-NEG-01 |
| Preconditions | Transaction captured 100,000 VND and already refunded 70,000 VND |
| Input | Request to refund an additional 40,000 VND for the same transaction |
| Action | Submit refund request |
| Expected result | Rejected for exceeding refundable balance; total refunded remains 70,000 VND |
| Side effect | No new 40,000 VND refund command created at the provider |
| Evidence | Response, refund records, total refunded amount, and integration logs with correlation ID |

### 3.3. A counterexample must lie within rule scope

A case failing applicability conditions does not necessarily refute the rule. For example, if policy applies only to successfully captured transactions, a refund request on a transaction that never captured funds is not a counterexample to the captured-transaction refund cap. It is a negative test for a different precondition.

Before concluding, confirm:

- Do the inputs belong to the domain where the rule applies?
- Is initial data consistent and properly prepared?
- Are there specified exceptions or special permissions?
- Is the observed behavior a final result or merely an intermediate state?
- Is evidence tied to the right object and run?

## 4. One-factor-at-a-time (OFAT)

OFAT starts from a baseline case. Each subsequent experiment changes only one factor; remaining factors, including initial state and environmental conditions, are held stable as far as possible.

For example, to investigate a discount policy, fix the cart, unit prices, currency, shipping region, timestamp, and configuration. Then vary only customer type or total amount to observe the effect.

### 4.1. Choosing a baseline

The baseline should be a valid case with a known or clearly specified outcome. Record all data and state required so later runs are reproducible.

A useful baseline has:

- A specific actor and permissions.
- Complete input data, with no hidden fields changing across runs.
- Known initial state and history.
- Controlled configuration, clock, and dependent services.
- Expected result derived from requirements.

Do not use a case with unknown data provenance as a baseline, because observed differences may come from stale state rather than the factor under test.

### 4.2. Changing only one factor

Suppose the rule grants 10% off for members with orders of 500,000 VND or more. The baseline is a member with subtotal 500,000 VND. The variants below change one factor at a time:

| Test | Customer type | Subtotal | Factor changed from baseline | Expected result |
|---|---|---:|---|---|
| OFAT-00 | MEMBER | 500,000 | Baseline | Receives 10% discount |
| OFAT-01 | GUEST | 500,000 | Customer type only | No discount |
| OFAT-02 | MEMBER | 499,999 | Subtotal only | No discount if threshold is 500,000 or above |
| OFAT-03 | MEMBER | 500,001 | Subtotal only | Receives 10% discount |

OFAT-01 isolates the effect of customer type while subtotal remains constant. OFAT-02 and OFAT-03 probe both sides of the threshold, changing only subtotal relative to the baseline. Tests must verify actual discount amount and payable amount, not only an `eligible` flag.

### 4.3. Recording the changed factor

Each variant should explicitly record:

- Baseline value.
- New value.
- Factors held constant.
- Expected result before running.
- Actual result after running.
- Observed discrepancy and explanatory hypothesis.

Explicitly recording the changed factor lets others verify conclusion validity. If customer type, subtotal, and promo code all change together, you cannot tell which factor produced the difference.

## 5. Commonly varied factors

Not only request data fields are test factors. In a business workflow, factors span multiple categories:

| Factor category | Examples | What to keep stable |
|---|---|---|
| Input values | Amount, quantity, product code, dates | Remaining fields and request format |
| Actor / permissions | Member, guest, manager, record creator | Business data and object state |
| State | Draft, pending approval, approved, closed | History and other preconditions |
| History | Attempt count, prior payments, prior rejections | Current state and input data |
| Time | Before, at, or after deadline | Clock, timezone, and reference timestamp |
| Configuration | Feature toggles, caps, policies | Build and fixture data |
| Dependent services | Success, timeout, rejection, duplicate callback | Request and initial business state |
| Event order / sequence | Submit before approval, callback before/after cancel | Event payload and object IDs |
| Environment | Locale, browser, API version | Other unrelated environment components |

Select factors based on hypotheses and risks. Do not vary every factor merely because it can vary; prioritize factors directly tied to the rule under investigation.

## 6. Combining OFAT with boundary values and equivalence partitioning

OFAT makes probing classes and boundaries clearer. For each numeric factor, hold other factors at the baseline and test representative values in each class or on both sides of a threshold.

For example, the daily transfer limit is 10,000,000 VND:

| Test | Transfer amount | Changed factor | Expected result |
|---|---:|---|---|
| LIM-01 | 9,999,999 | Baseline below threshold | Accept if balance and permissions valid |
| LIM-02 | 10,000,000 | Amount only, at threshold | Accept if rule permits equal to threshold |
| LIM-03 | 10,000,001 | Amount only, above threshold | Reject for exceeding limit |

To test the daily limit, prior daily transfer history must be fixed. If 9,000,000 VND was already transferred that day, a new 2,000,000 VND request may be rejected even though the single request amount is below the cap. History is a separate factor; create a dedicated test group to investigate it rather than accidentally changing it alongside amount.

For enums or partitions, pick one representative value at a time. For instance, switch `customerType` from `MEMBER` to `GUEST` while keeping cart, region, timestamp, and config constant.

## 7. Counterexamples from invariants and multi-step relationships

Some rules suit a counterexample approach because they must hold across many operations:

- Total refunds do not exceed captured amount.
- One order cannot have two successful payment transactions for the same payment attempt.
- A creator cannot self-approve a request if policy forbids it.
- A closed record cannot continue receiving normal updates.
- Total inventory quantity must not go negative after confirming an order.
- A repeatedly processed event must not cause repeated side effects.

For each invariant, identify object scope, check timing, and exceptions. Then look for action sequences likely to violate the invariant: duplicate submissions, concurrency, late events, switching actors, or acting in an inappropriate state.

For example, to test "creators cannot self-approve," keep the record and `Pending approval` state unchanged, then vary only the approving actor:

| Test | Submitting actor | Approving actor | Expected result |
|---|---|---|---|
| AUTH-01 | Employee A | Manager B with authority | Accept if B manages the proper scope |
| AUTH-02 | Employee A | Employee A | Reject; record stays pending approval; no audit entry as a successful approval |

If AUTH-02 is accepted, it is a counterexample to the separation-of-duties rule. Evidence must include the persisted actor, record state, and approval history.

## 8. OFAT has limits when factors interact

OFAT is effective for isolating single-factor effects from one baseline, yet does not guarantee detecting every interaction. If outcomes depend simultaneously on two factors, changing each factor individually from a baseline that fails both conditions may never trigger the branch under test.

For example, a promotion applies only when **customer is a member AND subtotal meets threshold**. If the baseline is a guest with subtotal below threshold:

- Changing only customer to member: still below threshold, no discount.
- Changing only subtotal up to threshold: still a guest, no discount.
- Only when both conditions change together does the discount appear.

Therefore, after OFAT, test known interactions using decision tables, pairwise/t-way, or full factorial combinations for high-risk rules.

| Complementary technique | When to use |
|---|---|
| Decision table | Outcome depends simultaneously on multiple Boolean or enum conditions |
| Pairwise / t-way | Many parameters exist and interactions must be covered with reasonable test count |
| Full factorial | Small number of factors and levels, or risk demands checking every combination |
| State transition testing | Outcome depends on event sequences or prior state |
| Property-based testing | Generating many inputs to verify a general property |

OFAT should be viewed as a single-factor investigation technique, not a complete interaction coverage strategy.

## 9. Minimizing counterexamples to pinpoint root cause

An initial counterexample may include unnecessary fields, steps, and factors. Minimization (or delta debugging) finds the simplest version that still reproduces the defect.

### 9.1. What can be minimized

- Remove input fields that do not affect the failure.
- Reduce element counts in arrays or lists.
- Lower numeric values toward the smallest threshold that still triggers the defect.
- Shorten event sequences or action step counts.
- Remove unrelated actors, permissions, or configurations.
- Replace complex data with simpler yet still valid data.

### 9.2. Minimization process

1. Save the original counterexample and evidence before making changes.
2. Partition inputs or action sequences into removable parts.
3. Drop one part, re-run, and check whether the failure still occurs.
4. Keep the change if the defect reproduces; revert if the defect disappears.
5. Repeat with remaining parts until no further simplification is possible within chosen scope.
6. Re-run the minimal case multiple times to confirm defect stability.

Example: a refund bug initially occurred across 20 transactions in a batch. After minimization, only one captured 100,000 VND transaction, one 70,000 VND refund, and one 40,000 VND refund request remained. This minimal case is easy to understand, easy to add to the regression suite, and pinpoints the exact violated invariant.

Do not minimize by accidentally turning a valid case into invalid data if the goal is checking rules in the valid domain. If investigating validation or bad data, clearly note test type and preserve the property under test.

## 10. Oracles and checking relations when exact results are hard to know

Counterexamples are valuable only when what counts as a violation is known. When exact expected results are hard to compute or no full oracle exists, use invariants and metamorphic relations derived from requirements.

Examples:

- **Monotonicity:** if fees increase with weight and other factors stay fixed, increasing weight must not reduce the fee if policy specifies a monotonic tariff.
- **Permutation invariance:** reordering line items does not change the total if order has no business meaning and no priority rules apply.
- **Idempotency:** resending the same request with the same idempotency key creates no extra transactions.
- **Additive relation:** invoice total must equal line-item subtotals plus fees minus discounts per confirmed formula.
- **Bounding relation:** cumulative refunded amount does not exceed refundable amount.

Metamorphic testing does not permit inventing relations merely because they seem plausible. Every relation must be backed by requirements, contracts, or approved invariants. For instance, permuting line items may affect priority pricing or ordered discounts; apply permutation invariance only when rules confirm order has no effect.

## 11. Controlling noise and ensuring reproducibility

When changing one factor while other conditions shift silently, conclusions can be wrong. Common sources of noise include:

- Shared data modified by other tests.
- System clock, timezone, or deadlines shifting between runs.
- Counters or history not reset.
- Caches, feature flags, or environment config changing.
- External services returning unstable results.
- Asynchronous events arriving late or in varying order.
- Random data without saved seeds.

To control noise:

1. Use dedicated fixtures or fresh object IDs per experiment.
2. Pin clocks and timezones when testing time.
3. Reset states and history back to the recorded baseline.
4. Stub or sandbox external services when controlling responses.
5. Save seeds, requests, responses, correlation IDs, and timestamps.
6. Re-run the counterexample to confirm stability.
7. Explicitly note any uncontrollable factors and their effects.

If a test fails intermittently, do not rush to treat it as a solid counterexample. First investigate race conditions, shared data, timing, and environmental dependencies. An intermittent defect can still be a real defect, yet requires appropriate evidence and reproduction steps.

## 12. Recording exploration results as maintainable test cases

Findings from an exploration session must become clear test cases so others can re-run them. A minimal record should include:

| Field | Content |
|---|---|
| Test ID | Unique and stable identifier |
| Requirement / hypothesis ID | Rule or hypothesis under test |
| Technique | Counterexample, OFAT, boundary, decision table, or combined |
| Baseline | Original data and state |
| Changed factor | Varied factor and before/after values |
| Preconditions | Actor, permissions, history, config, and environment |
| Steps | Ordered actions |
| Expected result | Outcome derived from requirements or invariants |
| Actual result | Observed outcome |
| Evidence | Request/response, stored data, events, logs, and screenshots if needed |
| Reproducibility | Seed, clock, fixture, build, and reset method |
| Conclusion | Pass, fail, inconclusive, or needs requirement clarification |

If a defect is found, retain the minimal counterexample in the regression suite. Regression tests should check both the fixed defect and neighboring behaviors at risk of being affected.

## 13. Complete investigation example using OFAT and counterexamples

Suppose the rule is: "Members get 10% off when item subtotal is 500,000 VND or more; guests receive no discount." The team notices some guest orders receiving discounts.

**Step 1 — Form hypothesis:** customer type and subtotal govern discount eligibility. For guests, discount must equal 0 regardless of subtotal.

**Step 2 — Choose baseline:** guest customer, subtotal 500,000 VND, fixed cart, no coupon, same currency and config.

**Step 3 — Vary one factor:** vary only subtotal down to 499,999 VND and up to 500,001 VND; then return to baseline and vary only customer type to member.

**Step 4 — Observe:** if guests still get a discount, record this as a counterexample to "guests receive no discount." If it occurs only with a coupon, the coupon becomes a factor requiring separate investigation.

**Step 5 — Check interactions:** use a decision table to test all four combinations of customer type and threshold satisfaction. Do not rely solely on OFAT to claim coverage of AND conditions.

**Step 6 — Minimize and save tests:** keep the minimal cart, drop coupons if unnecessary, capture exact actor and data, then turn the failing case into a regression test.

The post-investigation test matrix could be:

| Test ID | Customer type | Subtotal | Coupon | Expected result |
|---|---|---:|---|---|
| EXP-01 | GUEST | 499,999 | None | No discount |
| EXP-02 | GUEST | 500,000 | None | No discount |
| EXP-03 | GUEST | 500,001 | None | No discount |
| EXP-04 | MEMBER | 499,999 | None | No discount |
| EXP-05 | MEMBER | 500,000 | None | 10% off |
| EXP-06 | MEMBER | 500,001 | None | 10% off |
| EXP-07 | GUEST | 500,000 | Valid code | Per separate coupon rules; do not apply member perk |

EXP-07 is included to investigate coupon interaction if policy defines combined rules. If coupons fall outside the initial hypothesis scope, keep it as a separate test instead of mixing it into OFAT conclusions.

## 14. Common mistakes

| Mistake | Consequence | How to fix |
|---|---|---|
| Overly broad or vague hypothesis | Cannot determine refutation condition | Clearly specify scope, preconditions, and expected result |
| Changing multiple factors at once yet calling it OFAT | Cannot tell which factor changed the result | Use a baseline and change only one factor per run |
| Using OFAT to claim interaction coverage | Misses rules depending simultaneously on multiple factors | Supplement with decision tables or combinatorial tests |
| Treating every odd case as a counterexample | May confuse out-of-scope data or environment errors | Check preconditions and rule applicability domain |
| Not confirming expected results before running | Interpreting results subjectively after seeing output | Derive oracles from requirements or approved invariants |
| Keeping counterexamples overly complex | Hard to reproduce and pinpoint root cause | Minimize inputs and action sequences |
| Silently altering baseline across runs | Noisy conclusions | Fix fixtures, states, clocks, and config |
| Only logging bugs without creating tests | Defects may reappear | Create regression tests with IDs and evidence |
| Inventing metamorphic relations | Tests may assert wrong valid behavior | Trace each relation to requirements or policy |

## 15. Application workflow and checklist

1. **Choose rule to investigate:** prioritize new, complex, defect-prone, or high-impact rules.
2. **Write hypothesis:** state conditions, scope, and predicted behavior.
3. **Select valid baseline:** record actor, data, state, history, and config.
4. **Pick factor to vary:** define before/after values and hold other factors steady.
5. **Execute OFAT:** vary one factor per run and log results.
6. **Seek counterexamples:** probe boundaries, failure branches, event sequences, and risky invariants.
7. **Test interactions:** use decision tables, pairwise/t-way, or full factorial when needed.
8. **Minimize failing case:** preserve the defect while stripping unnecessary data and steps.
9. **Verify evidence:** inspect responses, states, stored data, and side effects.
10. **Convert to regression tests:** record test ID, requirement, baseline, changed factor, expected result, and reproduction method.

Before concluding, self-check:

- Can the hypothesis be confirmed or refuted by concrete observations?
- Is the baseline valid and reproducible?
- Did each OFAT run change only one recorded factor?
- Were all other factors truly held stable?
- Were interactions undetectable by OFAT also tested?
- Does the counterexample fall within the rule's scope of application?
- Do expected results trace to confirmed requirements or invariants?
- Was the failing case minimized and re-run?
- Is evidence sufficient for traceability and reproduction?
- Were findings converted into regression tests when appropriate?

## 16. Conclusion

Counterexamples test a hypothesis by finding a concrete case where the hypothesis fails. OFAT investigates each factor's individual effect by keeping a baseline steady and varying one variable at a time. When used properly, the two techniques isolate conditions driving behavior, clarify unspecified rules, and expose defects in business flows.

OFAT does not fully uncover all interactions, and counterexamples hold value only when cases lie inside rule scope and use reliable oracles. Combine them with boundary values, decision tables, state testing, and combinatorial techniques; minimize findings into reproducible tests; and link tests with requirements, evidence, and execution results. As a result, exploration produces maintainable test cases with lasting regression value.
