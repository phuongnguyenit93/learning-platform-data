# Determining the Right Result Independently of Implementation

## Learning Objectives

After completing this lesson, learners will be able to:

1. Explain what a test oracle is and why a test needs an independent basis to determine expected results.
2. Select suitable oracle sources from specifications, approved examples, mathematical models, invariants, reference implementations, or metamorphic relations.
3. Distinguish justified expected results from results copied directly from the implementation under test.
4. Design metamorphic testing and differential testing when no simple expected output exists for every input.
5. Identify oracle bias, common-mode failures, stale golden data, and overly broad assertions.
6. Combine multiple oracles to verify output values, data relationships, and observable behavior.
7. Calculate expected results for a sample transaction, explain each step, and turn calculations into reproducible assertions.

## 1. Why is determining the expected result a distinct problem?

A test typically has three parts:

- **Input and initial conditions:** prepared data, state, and configuration.
- **Action:** the operation or function under test.
- **Actual result:** what the system actually returns or alters.

To conclude PASS or FAIL, the tester also needs the **expected result**—the correct outcome according to authoritative requirements or rules. The source used to determine the correct outcome is called the **test oracle**.

For example, an order total function returns 493,000 VND. This number is meaningful only if we have an independent basis to know that for the given items, discount, and shipping fee, the true total must be 493,000 VND. If the test author simply ran the function and copied 493,000 into the assertion without checking the rules, the test might be validating the implementation's own bug.

A test can run reliably, have many assertions, and achieve high coverage yet remain untrustworthy if its expected result is wrong. This is why test design must treat the oracle as a core design element, not a value pasted in at the end.

## 2. What is a test oracle?

A **test oracle** is a source or method used to determine whether an observed result is correct. An oracle can provide a specific value, a valid set of values, a condition, an invariant, or a relationship across multiple runs.

Examples of oracles:

- A business specification stating a locked account cannot log in.
- An approved pricing table specifying fees by zone and service type.
- A mathematical formula determining total payable amount.
- An invariant requiring balances after a transfer to preserve total funds between two accounts.
- An independent reference implementation computing results from a verified model.
- A metamorphic relation requiring item reordering not to change the order total.
- An independent reference system providing results for comparison under equivalent conditions.

An oracle need not answer with a single number. For search, the oracle might be the condition that every result satisfies the filter. For an optimization algorithm, the oracle might be quality bounds or properties every valid solution must satisfy.

### 2.1. Characteristics of a trustworthy oracle

A good oracle should have:

1. **Clear provenance:** clarity on which requirement, contract, standard, reference data, or model the rule comes from.
2. **Appropriate independence:** not taking answers from the very code under test.
3. **Determinism:** others can apply and understand it the same way.
4. **Scope alignment:** the oracle applies to the exact version, locale, timestamp, and test conditions.
5. **Verifiability:** it can be reviewed, recalculated, or cross-checked.
6. **Sufficient precision:** clear units, precision, rounding, and tolerance.
7. **Maintainability:** when rules change, the oracle has an owner and controlled updates.

### 2.2. Independence does not require coming from another system

An oracle can live in the same repository or test suite, provided how expected values are determined does not depend on the logic under test in the same error-prone way.

Example:

- The implementation calculates fees using complex branching logic.
- The test oracle uses a business-owner-approved fee table and a simple lookup.

Both parts can reside in the same project while having independent rule sources and calculation methods. Conversely, two separate modules can still both be wrong if they copy the same buggy formula.

## 3. Using specifications as an oracle

Specifications, requirements, acceptance criteria, API contracts, business policies, or standards are primary oracle sources when clear and approved.

### 3.1. Turning prose into testable criteria

Suppose a requirement states:

> An order gets a 10% discount when the merchandise total before shipping reaches at least 500,000 VND. Shipping fee is not discounted. Tax is excluded from this scope.

From this requirement we extract:

- Subtotal is the sum of quantity times unit price across all line items.
- Discount condition is subtotal greater than or equal to 500,000 VND.
- Discount equals 10% of subtotal when the condition holds; otherwise 0.
- Shipping fee is added after the discount and does not count toward subtotal.
- Total payable equals subtotal minus discount plus shipping fee.

The specification has become calculable, testable rules.

### 3.2. Clarifying unspecified details

The specification might not yet clarify:

- Does the 500,000 VND threshold include exactly 500,000?
- To which currency unit is the discount rounded?
- If fractional amounts occur, is half-up, half-even, or another rule used?
- Is there a maximum discount cap?
- Are already-discounted items eligible?
- Do coupons stack with membership programs?

Do not guess expected results for unspecified cases. Record clarification questions and seek confirmation from the business owner. If testing must proceed while waiting, mark assumptions and scope conclusions accordingly.

### 3.3. Checking specification version and applicability

An oracle valid in a previous version may become wrong after a policy change. Record:

- Requirement ID or version.
- Effective date.
- Applicable audience and scope.
- Relevant locale, currency, or timezone.
- Approver if required by workflow.

Do not use draft documents, old comments, or unapproved chats as official oracles without explicitly noting their status.

## 4. Using approved examples and golden datasets as an oracle

Business-confirmed examples make highly useful oracles, especially for calculations, formatting, transformations, and API responses.

### 4.1. Golden examples

A golden example is a confirmed input/output pair. Example:

| Input | Expected output |
| --- | --- |
| Subtotal 400,000, shipping 25,000 | Total 425,000 |
| Subtotal 500,000, shipping 25,000 | Total 475,000 |
| Subtotal 520,000, shipping 25,000 | Total 493,000 |

This table is valid only if the 10% discount rule from a 500,000 VND threshold is confirmed and no tax or other adjustments apply.

### 4.2. When is golden data useful?

- APIs with reviewed standard responses.
- Export files with reference structure and content.
- Reports with sample datasets and reconciled totals.
- Format converters with confirmed input/output pairs.
- Migrations with approved source snapshots and target results.

### 4.3. Risks of golden data

Golden files can contain bugs or go stale. Never auto-update expected snapshots simply because actual output changed. Before accepting a change, ask:

- Did requirements change?
- Is the new behavior approved?
- Does the snapshot include variable fields like timestamps, IDs, or ordering?
- Should any fields be normalized or ignored per contract?
- Who reviews and approves the new expected output?

Golden data is an oracle when backed by provenance and governance; it is not truth merely because it is committed in the repository.

## 5. Using mathematical models as an oracle

For calculations or algorithms with clear rules, a mathematical model often provides an independent, recalculable oracle.

### 5.1. Separating formula from implementation

Simple order total example:

\[
\text{Subtotal} = \sum_{i=1}^{n} q_i \times p_i
\]

\[
\text{Discount} =
\begin{cases}
0.10 \times \text{Subtotal}, & \text{if Subtotal} \geq 500{,}000\\
0, & \text{if Subtotal} < 500{,}000
\end{cases}
\]

\[
\text{Total Payable} = \text{Subtotal} - \text{Discount} + \text{Shipping}
\]

This is the specification-level model. Implementation may use objects, services, databases, or complex pipelines; the oracle only needs to express the rule independently.

### 5.2. Watch units and precision

For currency:

- Choose a clear unit, such as integer dong or the smallest supported minor unit.
- Avoid binary floating-point for monetary arithmetic where representation error can occur.
- Use `Decimal` or integer minor units appropriate to the currency.
- Apply rounding at the exact step specified.
- Do not round each line item individually if rules require summing exact amounts before rounding the total.

For time:

- Distinguish UTC timestamps from local times.
- Specify inclusive/exclusive boundaries.
- Choose the proper clock for calendar time vs. elapsed duration.

For measurements:

- Document units.
- Define tolerances.
- Distinguish measurement error, rounding error, and algorithmic error.

### 5.3. A simple model can beat a duplicate of production code

A reference function does not need to mirror production architecture. If production uses SQL queries and multiple service layers, the oracle can use a direct calculation over a small dataset. The goal is expressing the same rule independently, making it easy to review and unlikely to share the same bug.

## 6. Using invariants as an oracle

An **invariant** is a property that must always hold across all valid states or after a group of valid operations. Invariants are especially useful when it is hard to know every exact output, yet you know what must never break.

### 6.1. Balance invariants

When transferring funds between two accounts in the same system, with no fees or external adjustments:

\[
\text{Balance}_A^{before} + \text{Balance}_B^{before}
=
\text{Balance}_A^{after} + \text{Balance}_B^{after}
\]

Additionally:

- Sender's balance decreases by the exact transfer amount.
- Recipient's balance increases by the exact transfer amount.
- The transaction is recorded exactly once.
- No account outside the transaction scope is altered.

These invariants can expose bugs even without knowing the entire internal state beforehand.

### 6.2. Data invariants

- Every order line item must reference an existing order.
- A unique transaction ID must not produce two payment records.
- Total warehouse stock must not go negative if negative inventory is prohibited.
- Every child record must belong to the proper owner or tenant.
- Record counts after transformation must obey defined filter and aggregation rules.

### 6.3. Algorithmic invariants

- Sorting must not alter the multiset of elements.
- Running a normalization function twice yields the same result if idempotency is required.
- The sum of allocated parts must equal the source total.
- Compressing then decompressing restores original content within lossless algorithm scope.
- Every search result must satisfy the specified filters and sort order.

### 6.4. Invariants require clear scope

Not every plausible-sounding property is truly an invariant. For example, “total balance always stays constant” fails if the system applies fees, interest, taxes, or external transfers. Document applicability conditions and exceptions.

## 7. Using an independent reference implementation

A **reference implementation** is a benchmark implementation used to compute or verify expected results. It is helpful when algorithms are complex or take many inputs.

Examples:

- Production uses a performance-optimized algorithm.
- Reference implementation uses brute-force over small inputs to find optimal solutions for comparison.
- Production uses distributed queries.
- Reference model uses sequential calculation over a small known dataset.

### 7.1. Conditions for a trustworthy reference implementation

- Built from the same approved specification.
- Substantially independent implementation approach compared to production.
- Independently reviewed or verified.
- Has confirmed example cases.
- Clear scope and data-size limits.
- Has version and owner.

### 7.2. Avoiding shared defects across implementations

If two implementations copy the same formula or share the same buggy library, they can return identical wrong answers. Agreement alone does not prove correctness.

To increase independence:

- Use different algorithms where feasible.
- Derive expected values from specification sources or approved examples.
- Independently review boundary rules.
- Supplement with invariants or metamorphic relations.
- Pick inputs capable of distinguishing the two implementations.

A reference implementation is a source of evidence, not an absolute oracle.

## 8. Metamorphic testing — checking relations across multiple runs

For some problems, knowing exact outputs for arbitrary inputs is difficult. However, you may know how results must change or stay invariant when inputs are transformed by a specific rule.

A **metamorphic relation** is a known relationship between one or more inputs and their corresponding outputs. Metamorphic testing verifies that relationship rather than requiring an isolated expected output for every single case.

### 8.1. Sorting example

For an input list:

- Ascending sort must produce a non-decreasing list.
- The multiset of elements before and after must match.
- Sorting an already-sorted list again must yield the same result.

You do not need to hard-code the full output list for every input; these relations still catch many defects.

### 8.2. Proportional calculation example

If a fee function scales linearly with quantity within a tier lacking fixed fees or thresholds, doubling quantity must double the variable fee portion.

The condition “within a tier” is critical. If fixed fees or tiered discounts apply, linear scaling no longer holds.

### 8.3. Order total example

Given the same items, unit prices, discount policy, and shipping fee:

- Swapping the order of line items must not change subtotal or total.
- Adding a line with quantity 0 must not change the total if rules allow zero-quantity lines; if `quantity=0` is rejected, the expected outcome is a validation error.
- Increasing one item's quantity by 1 increases subtotal by that item's exact unit price.

If an increase crosses a discount threshold, total payable may shift per discount rules. Never apply a naive relation while ignoring business conditions.

### 8.4. Data transformation examples

- Encoding then decoding in the same lossless format must restore original data.
- Normalizing a string twice must give the same result as once if normalization is idempotent.
- Converting a timestamp from UTC to another timezone and back to UTC must preserve the same instant.
- Filtering a dataset with a stricter predicate must not return more records than a broader predicate.

### 8.5. Limitations of metamorphic testing

A metamorphic relation is itself an assumption that needs verification. If a relation is wrong or misses preconditions, tests can yield false failures or miss bugs. Derive relations from specifications, math, or confirmed properties; document applicability domains and exceptions.

## 9. Differential testing — comparing multiple executions

**Differential testing** compares outputs from two or more implementations, versions, environments, or reference systems on identical inputs to spot discrepancies.

Examples:

- Comparing a new parser against an old parser on the same dataset.
- Comparing two algorithm implementations across generated inputs.
- Comparing source system reports against a data warehouse after transformation.
- Comparing the same API across two builds when no contract change occurred.

### 9.1. Basic workflow

1. Select identical inputs and conditions.
2. Execute across the implementations or systems being compared.
3. Normalize permitted variations, such as generated IDs or uncommitted ordering.
4. Compare contracted fields and properties.
5. Investigate discrepancies against the test basis.
6. Save inputs, versions, outputs, and evidence.

### 9.2. A difference does not automatically mean one side is wrong

Two systems may have different policy versions, rounding rules, or supported scopes. Before concluding, verify:

- Same requirements and version?
- Same data, timezone, locale, and configuration?
- Which fields are permitted to differ?
- Are there precision or ordering differences?
- Which system is the authoritative reference?

Differential testing exposes disagreements. Determining which side is right still requires an independent oracle or adjudication rule.

### 9.3. Combining differential and metamorphic testing

You can run multiple implementations on an input, then apply metamorphic relations to the results. This combination helps detect:

- One implementation diverging from the rest.
- All implementations violating a shared invariant.
- Outputs changing incorrectly when inputs are transformed.

Agreement across implementations increases confidence, though it does not rule out common-mode failures.

## 10. Oracle bias and sources of distortion

Oracles can be wrong too. **Oracle bias** occurs when how expected results are determined carries prejudice, wrong assumptions, or influence from the implementation itself, causing tests to validate incorrect behavior.

### 10.1. Copying the implementation for expected values

If a test calls a helper computing expected values using the same algorithm as production, both sides can share the same bug.

**Improvement:** take rules from confirmed specifications, compute via a simple independent model, or use reviewed standard examples.

### 10.2. Anchoring — clinging to the first output

A test author runs the implementation once, sees an output, and treats it as the answer. Subsequent tests encode that output without verifying it.

**Improvement:** determine expected results before running, or have another person review expected values independently.

### 10.3. Confirmation bias — seeking only supporting evidence

An author picks only inputs where the implementation works and skips boundary values or cases contradicting assumptions.

**Improvement:** actively pick counterexamples, boundary values, negative cases, and risky combinations.

### 10.4. Common-mode failure

Two seemingly independent oracles can both fail because they share:

- A flawed specification document.
- A buggy library.
- An outdated lookup table.
- A copied formula.
- An ambiguous interpretation.

**Improvement:** combine genuinely independent sources, review rules, and cross-check with invariants or alternative examples.

### 10.5. Stale golden master

An old snapshot is kept as expected after requirements change. Tests stay green while protecting obsolete behavior.

**Improvement:** attach version, owner, and effective date to golden data; update only after changes are confirmed.

### 10.6. Overly wide tolerance

If an assertion allows excessive deviation, tests can PASS even when results miss requirements.

**Improvement:** derive tolerance from specifications, measurement precision, or approved technical limits. Document units and calculation rules.

### 10.7. Overly tight tolerance

Comparing floating-point numbers with exact equality can fail tests due to valid representation rounding.

**Improvement:** use `Decimal` for money, or justified tolerances for measurements and numerical algorithms. Do not loosen tolerances arbitrarily just to make tests green.

## 11. Selecting oracles by problem type

| Problem type | Suitable oracle | Supplementary evidence |
| --- | --- | --- |
| Clear business rules | Requirements, acceptance criteria, decision tables | Approver, version, boundary examples |
| Deterministic calculations | Mathematical formulas and independently calculated examples | Units, rounding, precision |
| Data and transactions | Invariants, reconciliation, reference data | Counts, aggregates, keys, and relations |
| Complex algorithms | Reference implementation, mathematical properties | Verified small inputs, invariants |
| Exact output unknown | Metamorphic relations | Applicability domain and transformation conditions |
| Multiple implementations | Differential testing | Output normalization and adjudicating source |
| UI or content | Design specs, accessibility criteria, approved examples | Manual review and visual evidence |
| Performance | SLOs, thresholds, and workload models | Metrics, percentiles, error rates, and environment |

A single test can use multiple oracles. For instance, a money transfer test can check the response per API contract, balances via a mathematical model, total funds via an invariant, and logs per audit requirements.

## 12. Process for building an independent oracle

### Step 1 — Define the behavior under test

State inputs, initial state, actions, and outcome scope clearly. Avoid designing an oracle for an undefined target.

### Step 2 — Identify the source of truth

Locate approved requirements, contracts, business rules, standards, or models. Record version and owner.

### Step 3 — Choose how to represent expected results

Pick one or more representations:

- Concrete values.
- Valid value set or acceptance range.
- Formulas or models.
- Invariants.
- Reference implementation.
- Metamorphic relations.
- Differential comparison.

### Step 4 — Verify independence

Ask:

- Were expected values derived from actual outputs?
- Does the oracle copy production code?
- Do both sides share dependencies or assumptions?
- Has someone else reviewed the rules?

### Step 5 — Check boundaries and counterexamples

Select normal data, boundaries, invalid inputs, and cases distinguishing competing interpretations.

### Step 6 — Define precision and tolerance

Record units, rounding, timezones, ordering, and permitted variable fields. Do not leave these rules hidden in code.

### Step 7 — Write assertions and preserve evidence

Assertions must clearly state expected and actual. For complex results, save intermediate values or traces so others can recalculate.

### Step 8 — Review and maintain the oracle

When requirements change, update the oracle under change control. Never blindly accept a new snapshot just because tests turned red.

## 13. Code example: expected values independent of implementation

Suppose a test checks an order total calculation function. Confirmed rules:

- Subtotal is the sum of quantity times unit price.
- If subtotal is 500,000 VND or more, apply a 10% discount on subtotal.
- Shipping fee is added after discount and is not discounted.
- Tax is not calculated in this test.

The test can use fixed expected literals calculated and reviewed independently:

~~~python
from decimal import Decimal

def test_order_total_for_approved_example():
    # Arrange
    items = [
        {"sku": "A", "quantity": 3, "unit_price": Decimal("120000")},
        {"sku": "B", "quantity": 2, "unit_price": Decimal("80000")},
    ]
    shipping_fee = Decimal("25000")
    expected_subtotal = Decimal("520000")
    expected_discount = Decimal("52000")
    expected_total = Decimal("493000")

    # Act
    result = checkout(items, shipping_fee)

    # Assert
    assert result.subtotal == expected_subtotal
    assert result.discount == expected_discount
    assert result.total_payable == expected_total
~~~

Expected values are not obtained by calling `checkout` again. They are computed from approved rules and can be recalculated by someone else using a spreadsheet or by hand.

A reference model can supplement this across many inputs, yet should not copy production code structure verbatim. For small examples, reviewed expected literals are usually easier to inspect and less prone to sharing the same bug.

## 14. Worked calculation problem: checking order total

This is a practice exercise in computing expected results before running the implementation.

### 14.1. Confirmed rules

1. Each line item has a quantity and unit price.
2. Subtotal equals the sum of quantity times unit price across all lines.
3. If subtotal >= 500,000 VND, apply a 10% discount on subtotal.
4. If subtotal < 500,000 VND, discount equals 0.
5. Shipping fee is 25,000 VND and is not discounted.
6. No taxes or other surcharges apply.
7. Values in the example are integer dong, so no rounding is needed.

### 14.2. Input data

| Item | Quantity | Unit price | Line total |
| --- | ---: | ---: | ---: |
| A | 3 | 120,000 | 360,000 |
| B | 2 | 80,000 | 160,000 |
| **Subtotal** | **5** |  | **520,000** |

### 14.3. Step-by-step expected calculation

**Step 1 — Calculate subtotal**

\[
3 \times 120{,}000 = 360{,}000
\]

\[
2 \times 80{,}000 = 160{,}000
\]

\[
\text{Subtotal} = 360{,}000 + 160{,}000 = 520{,}000
\]

**Step 2 — Check discount condition**

520,000 is greater than or equal to 500,000, so a 10% discount applies.

\[
\text{Discount} = 520{,}000 \times 10\% = 52{,}000
\]

**Step 3 — Calculate post-discount amount**

\[
520{,}000 - 52{,}000 = 468{,}000
\]

**Step 4 — Add shipping fee**

\[
\text{Total Payable} = 468{,}000 + 25{,}000 = 493{,}000
\]

**Independently calculated expected result: 493,000 VND**

Subtotal 520,000 − Discount 52,000 + Shipping 25,000.

### 14.4. Cross-checking via an alternative formulation

You can recalculate by grouping:

- Merchandise total for A and B: 520,000 VND.
- Remaining amount after discount: 90% of 520,000 = 468,000 VND.
- Plus shipping fee 25,000 = 493,000 VND.

Both calculations yield the same result. This is a simple cross-check to catch arithmetic slips when preparing expected values.

### 14.5. Additional invariants to check

- Subtotal equals the sum of line totals.
- Total item quantity is 5.
- Discount does not exceed subtotal.
- Discount equals exactly 10% of subtotal when threshold is met.
- Shipping fee is not discounted.
- Total payable equals subtotal minus discount plus shipping.

If the implementation returns 468,000 VND, it may have dropped the shipping fee. If it returns 515,000 VND, it may have added shipping without applying the discount. If it returns 488,000 VND, check whether it mistakenly discounted the shipping fee too. Oracles pinpoint the exact discrepancy instead of only reporting “wrong total.”

## 15. Applying metamorphic relations to the order total problem

Beyond the expected 493,000 VND, you can check these relations:

1. Swapping the order of line items A and B must not change subtotal or total payable.
2. Holding all else equal and adding one unit of item A increases subtotal by 120,000 VND.
3. As long as subtotal stays on the same side of the discount threshold with no other changes, discount obeys the specified ratio.
4. Shipping fee stays constant when only line item order changes.

Note: if adding quantity pushes subtotal across the 500,000 threshold, the discount may kick in. The relation between subtotal and total must account for that shift. Never assume total always rises by the exact unit price when discount policy can change.

## 16. Differential testing and transaction reconciliation

In real systems, you can reconcile:

- Checkout results against independent test calculations.
- Order service against the payment ledger.
- Transaction source against summary reports.
- A new pricing version against a verified reference model.

For example, every paid order needs one unique payment reference. When reconciling order store and payment ledger:

1. Select the same time range, currency, and transaction statuses.
2. Normalize timezones and accounting rules.
3. Compare transaction counts, total amounts, and reference keys.
4. Identify missing, duplicate, or mismatched records.
5. Investigate differences using transaction IDs and traces.

Do not conclude a system is buggy just because two reports differ if they use different cutoff times, statuses, or recognition rules. Align scope and data definitions first.

## 17. Common mistakes when defining oracles

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Taking actual as expected | Test validates the very output under test | Determine expected upfront from an independent source. |
| Copying production algorithm into helper | Both sides can share the same defect | Use specifications, simpler formulas, or a different implementation. |
| Auto-accepting new snapshots | Wrong behavior gets blessed as standard | Review changes and confirm against requirements. |
| Using ambiguous specs | Tests use arbitrary expected results | Clarify with owner before concluding. |
| Ignoring units and rounding | Wrong or flaky results | Record currency, precision, and rounding rules. |
| Overly wide tolerance | Real bugs slip through | Derive tolerance from approved criteria. |
| Overly tight tolerance | Tests fail on valid numerical precision | Use `Decimal` or justified tolerances. |
| Treating implementation agreement as truth | Common-mode failures go undetected | Add independent oracles and invariants. |
| Using unconditioned metamorphic relations | False failures or wrong conclusions | State applicability domain and exceptions. |
| Not versioning golden data | Stale expected values | Attach version, owner, and effective date. |
| Checking only a single output | Misses data relations or side effects | Combine values, invariants, and side observations. |

## 18. Test oracle review checklist

### Expected source

- [ ] Expected result has clear provenance.
- [ ] Requirements or rules are confirmed and at the right version.
- [ ] Unspecified cases are clarified or documented as assumptions.
- [ ] Golden data has an owner and update history.

### Independence

- [ ] Expected values are not taken directly from actual outputs.
- [ ] Oracle does not copy production logic verbatim.
- [ ] Reference implementation uses an independent approach and is reviewed.
- [ ] Common-mode failures and bias are considered.

### Accuracy

- [ ] Units, precision, and rounding are explicit.
- [ ] Timezones, ordering, and variable fields are specified.
- [ ] Tolerances are justified.
- [ ] Suitable boundary data and counterexamples exist.

### Evidence and maintenance

- [ ] Assertions express expected and actual clearly.
- [ ] Invariants or metamorphic relations have clear applicability conditions.
- [ ] Differential comparisons use matching scope and config.
- [ ] Oracles can be reviewed, recalculated, and updated under control.

## 19. Practice exercises

### Exercise 1 — Independent expected calculation

An order contains:

- 4 units of item A, unit price 75,000 VND.
- 1 unit of item B, unit price 180,000 VND.
- 5% discount if subtotal is 400,000 VND or higher.
- Shipping fee 20,000 VND, not discounted.
- No tax.

Calculate subtotal, discount, and total payable before running any code.

**Self-check guide:**

\[
4 \times 75{,}000 + 1 \times 180{,}000 = 480{,}000
\]

Subtotal meets the threshold. Discount = 480,000 × 5% = 24,000 VND. Total payable = 480,000 − 24,000 + 20,000 = **476,000 VND**.

### Exercise 2 — Spotting an implementation-dependent oracle

A test calls `calculate_total(input)` for actual, then calls a helper that copies the exact conditional branches and formula of `calculate_total` to compute expected. Why is this approach not independent?

**Self-check guide:** Both parts can contain the same bug or rule misinterpretation. Use confirmed requirements, independently calculated example sets, invariants, or a structurally different reference model.

### Exercise 3 — Building invariants

An operation transfers 200,000 VND from account A to B, with no fee. State at least four properties that must hold after the operation.

**Self-check guide:** A decreases by exactly 200,000; B increases by exactly 200,000; total balance A+B stays constant; transaction is recorded once; other accounts remain untouched; transaction status matches contract.

### Exercise 4 — Writing metamorphic relations

A function sorts a list of numbers in ascending order. State three checkable relations without hard-coding outputs for every input.

**Self-check guide:** Output is non-decreasing; element multiset is preserved; sorting the output again leaves it unchanged; reversing the input then sorting gives the same result when tie-breaking preserves content.

### Exercise 5 — Analyzing a differential mismatch

Two systems report total revenue differing by 2%. List what must be verified before concluding one system has a defect.

**Self-check guide:** Same time range and timezone; same currency; same included order statuses; refunds/chargebacks; data cutoff times; fees and taxes; rounding rules; pipeline lag; duplicate or missing records. Compare against an authoritative oracle only after normalizing scope.

## Key Takeaways to Apply

A reliable test needs expected results grounded independently of the implementation under test. Prioritize confirmed specifications, standard examples, mathematical models, and invariants. When exact outputs for all inputs are unknown, use reference implementations, metamorphic relations, or differential checks while understanding their limits and common-mode failure risks.

Before accepting an oracle, ask where it comes from, whether it shares production's assumptions, whether version and conditions match, and whether someone else can verify it. For calculations, compute expected values yourself and note units and rounding; for data, check invariants and reconciliation; for algorithms, check relations and compare independent implementations. A strong oracle turns a test run into explainable, reviewable, actionable evidence.
