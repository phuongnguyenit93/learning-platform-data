# Monotonicity, Proportionality, and Applicability Limits

In many systems, testers cannot easily precompute the exact result for every input. A calculation may combine pricing, taxes, discounts, quotas, rounding, and rules segmented by customer tier. When there is no concrete expected result for each individual case, we can still verify relationships across outputs from two or more executions. For example, if item quantity increases while other factors stay fixed, the pre-discount subtotal usually must not decrease; if an amount doubles within a linear region, the corresponding result may double; if outputs are capped, increasing inputs beyond the threshold must not push outputs past the cap.

This is the foundation of **metamorphic testing**. Instead of asking only "what is the exact output for this input?", testers ask "when the input changes in a specified way, what relation must hold on the output?". This lesson focuses on three key relation categories: **monotonicity**, **proportionality**, and **applicability limits**.

Within **VALIDATION_TESTING_TEST_DESIGN**, these relations turn business rules into tests with concrete inputs, expected relations, and clear traceability. They are especially helpful for calculations, data processing, ranking, allocation, pricing, and features with vast input combinations. However, relations hold only within defined domains and conditions. Ignoring thresholds, caps, eligibility rules, or rounding policies can create faulty oracles and false defect reports.

## 1. What Is a Metamorphic Relation?

A **metamorphic relation (MR)** describes the expected relationship between the output of an initial input and the outputs of one or more inputs transformed from it.

Let the function under test be \(f\), the initial input be \(x\), and the input transformation be \(T\). The metamorphic relation can be written generally as:

\[
R(f(x), f(T(x)))
\]

Where:

- \(x\): source input.
- \(T(x)\): input produced by an intentional transformation.
- \(f(x)\): source output.
- \(f(T(x))\): post-transformation output.
- \(R\): relation that both outputs must satisfy.

An MR does not necessarily require both outputs to be equal. They may increase, decrease, stay unchanged, scale proportionally, or fall within a defined interval.

For example, for a pre-discount cart subtotal function:

\[
total(items) = \sum_{i=1}^{n} price_i \times quantity_i
\]

If a product with positive price and positive quantity is added, the new total must exceed the old total:

\[
total(items + item) > total(items)
\]

This relation enables testing without knowing exact totals for every cart beforehand, provided conditions on price, quantity, currency, and pricing state hold.

### 1.1. How Does Metamorphic Testing Address the Oracle Problem?

In some domains, computing an independent expected result is difficult:

- Predictive models with probabilistic outputs.
- Search engines with complex ranking.
- Data analytics over massive datasets.
- Optimizers with multiple near-equivalent solutions.
- Pricing engines with multi-layered rules.
- Converters or image processors whose outputs resist direct comparison.

Without exact oracles, testers can still verify confirmed properties or relations. For instance, when simply increasing input record volume, counted valid records must not decrease if no filters or limits changed.

An MR does not replace business oracles. It is a relational oracle that must be derived from requirements, algorithm specifications, or verified invariants.

### 1.2. Every Relation Requires Applicability Conditions

Never state "if input increases, output increases" without specifying:

- Which input quantity increases?
- Are other inputs held constant?
- Across which data domain does it increase?
- Are there free-tier thresholds, caps, or pricing brackets?
- Are eligibility or status conditions involved?
- Are outputs rounded or normalized?

A complete MR must specify both the relation and preconditions. Expressed as:

\[
C(x) \land C(T(x)) \Rightarrow R(f(x), f(T(x)))
\]

Where \(C\) is the condition ensuring both source and transformed inputs lie within the domain where the relation is defined.

## 2. Monotonicity Relations

**Monotonicity** describes how the output shifts when one input moves in a single direction while other relevant factors remain fixed.

It is common in features calculating totals, counts, consumption, scores, costs, quotas, and rankings.

### 2.1. Monotonically Non-Decreasing

Function \(f\) is non-decreasing over domain \(D\) if:

\[
x_1 \le x_2 \Rightarrow f(x_1) \le f(x_2)
\]

When the input increases or stays unchanged, the output must not decrease.

Examples:

- Increasing product quantity does not lower pre-discount item subtotal.
- Increasing usage minutes does not lower billable minutes.
- Increasing valid records in a dataset does not lower total valid record count if filters remain unchanged.
- Increasing consumed storage does not lower the used-capacity counter.

Non-decreasing does not mean strictly increasing. Outputs may stay constant across segments due to rounding, thresholds, caps, or tiered billing brackets.

### 2.2. Monotonically Non-Increasing

Function \(f\) is non-increasing if:

\[
x_1 \le x_2 \Rightarrow f(x_1) \ge f(x_2)
\]

When the input increases, the output must not increase.

Examples:

- Increasing purchase amount may lower processing fee percentage by tier.
- Lowering risk score may prevent account restriction level from rising.
- Decreasing invalid record count must not lower valid record ratio if denominator and classification stay fixed.

Distinguish input metrics from output metrics. A rule saying "higher order amount means discount percentage does not decrease" differs from "absolute discount amount does not decrease".

### 2.3. Strict Monotonicity

A function is strictly increasing if:

\[
x_1 < x_2 \Rightarrow f(x_1) < f(x_2)
\]

Strictly decreasing is defined similarly with the inequality reversed.

Do not assume a non-decreasing rule is strictly increasing. For example, a counter capped at 100 stays at 100 when input grows from 100 to 101. If requirements state only "must not exceed 100", a test demanding outputs increase at every step is wrong.

### 2.4. Holding Other Factors Constant

When testing monotonicity along one variable, control all other variables affecting the output.

For instance, to verify subtotal rises with item quantity, hold fixed:

- Unit price.
- Currency.
- Customer tier.
- Voucher.
- Taxes and fees.
- Product status.
- Pricing configuration.
- Price-table effective timestamp.

If you simultaneously increase quantity and swap vouchers or customer tiers, the test no longer isolates the target relation.

### 2.5. Monotonicity with Multiple Inputs

For multivariate functions, monotonicity is typically defined per individual variable or via a partial order.

Example:

\[
f(quantity, unitPrice) = quantity \times unitPrice
\]

Holding `unitPrice` constant, increasing `quantity` does not lower `f`. Holding `quantity` constant, increasing `unitPrice` also does not lower `f` when both are non-negative.

You cannot infer that every simultaneous change to both variables increases the result. If `quantity` rises while `unitPrice` drops sharply, the total can decline. The MR must specify which variables change and which remain fixed.

## 3. Designing Tests for Monotonicity

To test monotonicity, construct an ordered pair or sequence of inputs and compare outputs against the defined relation.

### 3.1. Relation Template

Given input \(x\) and increment \(\Delta > 0\):

\[
x' = x + \Delta
\]

If the function must be non-decreasing on the target domain:

\[
f(x') \ge f(x)
\]

A test may record:

- Source input: x.
- Transformation: increase x by \(\Delta\).
- Preconditions: both x and x' are valid; all other variables stay unchanged.
- Expected relation: subsequent output is not less than initial output.
- Evidence: both inputs, both outputs, and environment conditions.

### 3.2. Cart Subtotal Example

Suppose pre-discount subtotal is computed from unit prices and quantities:

\[
subtotal = \sum price_i \times quantity_i
\]

Tests:

| Test | Cart | Transformation | Expected Relation |
|---|---|---|---|
| TC-MON-01 | 2 items, unit price 100,000 | Increase quantity to 3 | New subtotal greater than old subtotal |
| TC-MON-02 | 3 items, unit price 100,000 | Keep quantity unchanged | Subtotal equals old subtotal |
| TC-MON-03 | 3 items, unit price 100,000 | Increase quantity to 4 | New subtotal not less than old subtotal |

TC-MON-02 is an identity transformation, useful for catching unstable behavior under identical inputs and state.

The example above applies to pre-discount subtotal—do not automatically extend it to final totals after vouchers, taxes, or fees if those rules impose separate thresholds and limits.

### 3.3. Ordered Value Sequences

Rather than checking only two points, pick a sequence:

\[
x_1 < x_2 < x_3 < \ldots < x_n
\]

For a non-decreasing function, require:

\[
f(x_1) \le f(x_2) \le \ldots \le f(x_n)
\]

Sequences help spot instability within a segment or bracket. Select start points, midpoints, near-threshold points, and post-threshold points per business logic.

### 3.4. Distinguishing Output Values from Display Formatting

If the system renders prices rounded to display units, two distinct internal values might display identically. Decide whether the MR verifies:

- Stored or exact computed values.
- Rounded values per business rules.
- User-facing displayed values.

Pick the right observation layer. Never compare a raw internal value against a formatted display value and conclude the relation failed.

## 4. Proportionality Relations

**Proportionality** describes cases where the output scales by the same factor as the input or a reference quantity.

For a proportional function through the origin:

\[
f(kx) = kf(x), \quad k > 0
\]

For instance, if tax is a fixed rate of the taxable amount prior to rounding:

\[
tax(amount, rate) = amount \times rate
\]

When `amount` is multiplied by k and `rate` stays constant:

\[
tax(k \times amount, rate) = k \times tax(amount, rate)
\]

### 4.1. Proportionality Differs from Co-Directional Growth

A function can be non-decreasing without being proportional.

Example:

\[
f(x) = x + 100
\]

When x increases from 10 to 20, f increases from 110 to 120. The function is non-decreasing, yet:

\[
f(20) \ne 2f(10)
\]

Because of the fixed constant 100, direct proportionality through the origin does not hold.

Thus, testing monotonicity and testing proportionality serve different objectives.

### 4.2. Linear Relations with an Intercept

Some rules take the form:

\[
f(x) = ax + b
\]

Where b is a fixed component. When the input is scaled by k:

\[
f(kx) - b = k(f(x) - b)
\]

Proportionality applies only to the variable portion after subtracting fixed component b.

For example, a service fee consists of a 10,000 VND flat fee plus 2% of transaction value. Doubling transaction value does not necessarily double the total fee because the flat portion stays constant.

### 4.3. Proportional Tax Example

Suppose a flat 10% tax rate with no exemptions and prior to rounding:

| Taxable Amount | Tax Rate | Tax |
|---:|---:|---:|
| 100,000 | 10% | 10,000 |
| 200,000 | 10% | 20,000 |
| 300,000 | 10% | 30,000 |

MR:

\[
tax(2a, r) = 2 \times tax(a, r)
\]

Applicability conditions:

- Same product or service category.
- Same tax rate.
- Same taxable-base rule.
- No tax-free threshold or cap.
- Compare pre-rounding or apply specified rounding tolerance.

If the system rounds taxes to the smallest currency unit, the relation may hold only within a bounded margin. Do not demand exact equality when the specification permits rounding.

### 4.4. Scaling Aggregate Datasets

Certain proportional relations emerge when multiplying every record in a dataset by the same factor.

For example, if all transactions have their values doubled, total transaction value must also double when no limits or non-linear rules apply.

If only a subset of records is doubled, this relation no longer holds for the full dataset total. Transformations must be specified precisely.

## 5. Invariance Relations Under Scaling

Not every transformation increases or decreases outputs. Certain quantities must stay invariant when inputs vary in specific ways.

Examples:

- Duplicating every value and observation in a dataset keeps the arithmetic mean unchanged.
- Reordering elements leaves the sum unchanged if addition is commutative and arithmetic precision loss is negligible.
- Adding a duplicate record to a dataset leaves output unchanged if the function deduplicates by key.
- Changing display formatting leaves stored numeric values unchanged.

### 5.1. Mean Invariance Under Full Dataset Duplication

For set \(X = \{x_1, \ldots, x_n\}\), the mean is:

\[
mean(X) = \frac{\sum x_i}{n}
\]

If set \(X'\) is formed by repeating all of X exactly once:

\[
mean(X \cup X) = mean(X)
\]

This relation applies only if every record carries equal weight and no count limits, deduplication, or filters alter behavior.

### 5.2. Order Invariance

For a summation function over a list of values with no order-dependent side effects:

\[
sum([a,b,c]) = sum([c,a,b])
\]

This is a permutation relation. It can expose order-dependent processing bugs or dropped elements.

However, if the function processes sequentially, enforces step-by-step caps, or uses non-commutative operations, invariance may not hold. Confirm semantics before using it.

## 6. Bounded Relations: Floors, Caps, and Saturation

Many business rules constrain results to an interval or clamp results at a threshold.

### 6.1. Lower Bound (Floor)

An output with minimum value L must satisfy:

\[
f(x) \ge L
\]

Examples:

- Minimum service fee of 5,000 VND.
- Quality score never below 0.
- Remaining quota is non-negative.

As the input drops, the output may decrease until hitting L and then flatten out. Monotonicity may still hold, though it is no longer strictly increasing.

### 6.2. Upper Bound (Cap)

An output with maximum value U must satisfy:

\[
f(x) \le U
\]

Examples:

- Maximum 10,000 reward points per period.
- Transaction fee not exceeding 50,000 VND.
- Discount capped at 30% of eligible value.
- Retry attempts not exceeding configured limit.

Once the output hits the cap, further increasing the input may not raise the output.

### 6.3. Clamped Functions

A function may be bounded within an interval:

\[
g(x) = \min(U, \max(L, f(x)))
\]

Results always stay within \([L,U]\).

If f is non-decreasing, g is also non-decreasing. However, g may remain flat at L or U across certain input regions.

### 6.4. Capped Reward Points Example

Suppose each valid order earns 100 points, capped at 1,000 total points per period:

\[
points(n) = \min(100n, 1000)
\]

| Valid Orders | Points |
|---:|---:|
| 0 | 0 |
| 1 | 100 |
| 5 | 500 |
| 10 | 1,000 |
| 11 | 1,000 |
| 15 | 1,000 |

Relations to verify:

- Increasing order count does not lower points.
- Points never exceed 1,000.
- Prior to the cap, each valid order adds 100 points.
- After hitting the cap, points remain flat at 1,000.
- Invalid orders must not increase points.

Checking monotonicity alone is insufficient. You must also verify the cap and per-order increment rule inside the unsaturated domain.

## 7. Piecewise Relations and Applicability Thresholds

A business function may obey different rules across input regions. This is a piecewise function.

Example, transaction fee:

\[
fee(x) =
\begin{cases}
5.000, & 0 < x \le 100.000 \\
0, & x > 100.000
\end{cases}
\]

If policy waives the fee above 100,000 VND, the fee drops abruptly at the threshold. Non-decreasing monotonicity fails; non-increasing monotonicity may hold over this domain.

Another example is weight-based shipping fees:

\[
fee(w) =
\begin{cases}
20.000, & 0 < w \le 2 \\
30.000, & 2 < w \le 5 \\
50.000, & w > 5
\end{cases}
\]

This function is non-decreasing in weight, yet not proportional to weight.

### 7.1. Defining Each Region

For each piecewise rule, specify:

- Start and end conditions of the region.
- Whether endpoints are inclusive or exclusive.
- Formula within the region.
- Cross-region relationships.
- Caps or floors.
- Invalid input cases.
- Transition conditions between regions.

### 7.2. Testing Just Below, At, and Just Above Thresholds

Given threshold T, choose points:

\[
T-\epsilon,\quad T,\quad T+\epsilon
\]

For integers, \(\epsilon\) is typically 1 unit. For decimals, use specified precision. For timestamps, define resolution and timezone.

Example with a 100,000 VND free-shipping threshold:

| Test | Value | Objective |
|---|---:|---|
| TC-LIM-01 | 99,999 | Verify fee-bearing region |
| TC-LIM-02 | 100,000 | Verify inclusive boundary |
| TC-LIM-03 | 100,001 | Verify fee-waived region |

Do not infer boundary exclusivity solely from phrasing like "from 100,000 upward" if the system uses different currency units, taxes, or rounding. Rely on confirmed rules.

### 7.3. Never Extend an MR Across Region Boundaries

A relation may hold inside each region while failing when comparing two inputs across different regions. For instance, fees drop when an order hits a free-shipping threshold. Applying an assumption like "higher cart total means higher fee" across that threshold creates a broken oracle.

Design instead:
- Intra-region MRs.
- Dedicated MRs for region transitions.
- Boundary tests verifying transition points.
- Cap or floor tests after region transitions.

## 8. Eligibility Limits and Exclusions

Some rules apply only when entities are eligible. Examples:

- Vouchers apply only to specific product categories.
- Discounts apply only to qualifying membership tiers.
- Quotas apply only to verified transactions.
- Shipping fees apply only to serviceable zones.
- Reward points exclude canceled or refunded orders.

In these cases, quantity or amount alone is not enough. The MR must incorporate eligibility conditions.

### 8.1. Applicability Conditions Are Part of the MR

For example, increasing product quantity prevents reward points from dropping only when:

- The product is point-eligible.
- The order is in a valid status.
- The rewards program is active.
- Period point limits are not exceeded.

Written as:

\[
Eligible(x) \land Eligible(T(x))
\Rightarrow points(T(x)) \ge points(x)
\]

If a transformation strips eligibility, the relation may stop holding. That must be tested via a separate MR or decision table.

### 8.2. Distinguishing Inapplicable from Zero Output

A feature may represent ineligibility via:

- Numeric value 0.
- Null or absent output.
- Status code `NOT_ELIGIBLE`.
- Validation error.
- Not creating a record.

These representations are not equivalent. Expected results must match the real contract. Do not conflate "not applicable" with "applicable and equals 0".

### 8.3. Exclusion Conditions

Suppose a voucher excludes already-discounted items. Adding an excluded item to a cart might lower total discount even though total cart value rises.

This does not necessarily violate monotonicity because the voucher's applicability changed. Testers need distinct MRs for:
- Pre-voucher cart subtotal.
- Eligible subtotal.
- Discount amount.
- Final payable amount.

Each quantity can obey a different relation.

## 9. Distinguishing Input Changes from Business Output Changes

A common test design mistake is saying "increases" or "decreases" without specifying which quantity is being compared.

Example with a discount promotion:

- Cart value increases.
- Discount percentage increases or stays unchanged.
- Discount amount increases.
- Final payable amount increases or decreases.

These are four distinct quantities.

### 9.1. Percentage Discount Example

Suppose a 10% discount applies across the entire eligible cart:

\[
discount = 0.1 \times eligibleSubtotal
\]

When `eligibleSubtotal` grows, `discount` scales proportionally if there is no cap and conditions stay constant.

Payable total:

\[
payable = subtotal - discount
\]

If only `eligibleSubtotal` rises at a fixed 10% rate, `payable` still grows, though at a different slope than `subtotal`. If the voucher has a maximum discount cap, the relation changes once the cap triggers.

### 9.2. Tiered Discount Rate Example

A policy might raise discount rates by order tier:

| Eligible Value | Discount Rate |
|---|---:|
| Below 500,000 | 0% |
| 500,000 to below 1,000,000 | 5% |
| 1,000,000 and above | 10% |

When order value crosses a threshold, the discount rate steps up. Yet payable total does not necessarily decrease as order value increases, because the extra items still cost money.

Tests must verify separately:
- Discount percentage does not drop as eligible value increases, if specified by policy.
- Discount amount matches rate and cap.
- Payable total follows the exact formula.
- Each tier boundary is enforced correctly.

## 10. Limits from Rounding, Precision, and Units

Mathematical relations over real numbers may break when systems work with integers, decimals, currencies, or display formats.

### 10.1. Rounding

Suppose tax is computed as:

\[
tax = round(amount \times rate)
\]

When `amount` doubles, rounded `tax` may differ by one unit from twice the initial rounded tax. Therefore, the MR must specify:
- Per-line rounding vs. order-total rounding.
- Half-up, half-even, truncation, or other rounding modes.
- Smallest allowable currency unit.
- Acceptable tolerance.

Never invent tolerances just to pass tests. Tolerances must follow financial regulations or specifications.

### 10.2. Units and Conversions

A monotonic relation is meaningful only when units are consistent. Examples:
- 1 kg and 1,000 g denote the same mass.
- 1 hour and 60 minutes denote the same duration.
- Monetary values in two currencies cannot be compared directly without exchange rates and conversion timestamps.

You can build an MR for unit conversions:

\[
convert(kg \times 1000, g) = convert(kg, kg)
\]

Still, target precision and rounding rules must be defined.

### 10.3. Overflow and Technical Limits

When inputs grow very large, data types can overflow, lose precision, or get rejected. Monotonic relations on a business domain must not be extrapolated beyond valid technical bounds.

Specify:
- Valid value range.
- Numeric type and precision.
- Maximum accepted value.
- Out-of-bounds behavior.
- Whether decimals or smallest-unit integers are used.

## 11. Relations on Multidimensional Data

Many features take multiple input variables and cannot apply one simple relation across all data.

### 11.1. Selecting One Dimension to Transform

For function \(f(x_1, x_2, \ldots, x_n)\), pick one variable \(x_i\) to vary while holding all others constant:

\[
x_i' \ge x_i
\]

Then specify the relation between:

\[
f(x_1,\ldots,x_i,\ldots,x_n)
\]

and

\[
f(x_1,\ldots,x_i',\ldots,x_n)
\]

For instance, in shipping-fee calculation, verify:
- Weight increases while zone and delivery method stay fixed.
- Distance increases while weight and pricing region stay fixed.
- Package count increases while service type and packaging terms stay fixed.

Do not change all variables at once if your goal is verifying a single-dimension relation.

### 11.2. Variable Interactions

Rules may make a relation conditional on another variable. For instance, fees rise with distance under standard shipping but remain flat under flat-rate shipping.

Then the MR requires a guard condition:

\[
service = STANDARD \Rightarrow fee(distance_2) \ge fee(distance_1)
\]

A different relation applies when `service = FLAT_RATE`.

### 11.3. Using Decision Tables to Manage Conditions

| Service | Zone | Weight | Relation to Verify |
|---|---|---|---|
| STANDARD | In-zone | Increase | Fee does not decrease |
| STANDARD | Out-of-zone | Increase | Fee does not decrease within supported domain |
| FLAT_RATE | In-zone | Increase | Fee stays unchanged within package limit |
| FLAT_RATE | Out-of-zone | Increase | May be inapplicable or incur surcharges per policy |

This table shows how the same transformation yields different relations depending on conditions. Validate every cell against requirements.

## 12. Designing Verifiable Metamorphic Relations

A useful MR must be written precisely enough that another tester can build inputs, execute, and evaluate outputs.

### 12.1. Mandatory Components

| Component | Content |
|---|---|
| MR ID | Relation identifier |
| Objective | Property to verify |
| Function or feature | Observed output |
| Source input | Initial input |
| Transformation | Input transformation rule |
| Preconditions | Applicability conditions |
| Expected relation | Relationship between results |
| Tolerance | Grounded error margin, if applicable |
| Observable outputs | Quantities to compare |
| Evidence | Data and outputs from both runs |
| Requirement / Rule | Confirmation source for the relation |

### 12.2. Distinguishing Transformation from Output Relation

The transformation states how the input changes. The MR states how the outputs must relate.

Example:

- Transformation: multiply eligible product quantity by 2.
- Preconditions: unit price, category, status, voucher, and config remain constant; no cap; new quantity is valid.
- Expected relation: pre-discount subtotal doubles.

Writing only "test doubling quantity" without an expected relation leaves the test without an oracle.

### 12.3. One MR Can Use Multiple Transformations

Testing monotonicity can use:
- Incrementing input by one unit.
- Scaling input proportionally.
- Selecting a larger random value.
- Increasing up to just below a threshold.
- Increasing past a cap.

Every transformation must preserve applicability conditions. Never lump differing outcomes into one vague assertion.

## 13. Test Design Process for Monotonicity, Proportionality, and Limits

Follow this process to turn business rules into tests.

### Step 1: Identify Input and Output Quantities

Explicitly list which variable varies and which output metric is observed. Distinguish `subtotal`, `discount`, `fee`, `tax`, `payable`, `quota`, `count`, or `score`.

### Step 2: Confirm Rules from Authoritative Sources

Derive relations from requirements, approved formulas, API contracts, policies, or business owners. Never infer rules solely from current software behavior.

### Step 3: Define the Applicability Domain

Document validity conditions, customer types, statuses, regions, configurations, thresholds, caps, floors, and exclusions.

### Step 4: Choose the Relation Type

Identify whether the relation is:
- Non-decreasing or non-increasing.
- Strictly increasing/decreasing.
- Directly or inversely proportional.
- Linear with an intercept.
- Invariant.
- Bounded in an interval.
- Piecewise or conditional.

### Step 5: Pick Source Inputs

Select representative values in the valid domain, covering low, middle, high ranges, and required states.

### Step 6: Generate Transformed Inputs

Apply controlled transformations. Keep other factors fixed or document any simultaneous changes explicitly.

### Step 7: Define the Expected Relation

Write concrete inequalities, ratios, equalities, or tolerance bounds. Avoid phrases like "reasonable result" or "increases accordingly" unless quantified.

### Step 8: Test Boundaries and Region Transitions

Create tests just below, at, and just above thresholds; check caps, floors, and eligibility conditions.

### Step 9: Execute Pairs or Sequences

Run source inputs and variants under identical configurations. Log results, states, timestamps, and dependent data.

### Step 10: Evaluate and Trace

Compare results against the MR, classify pass/fail/blocked, store evidence, and link Requirement ID, Rule ID, MR ID, and Test Case ID.

## 14. End-to-End Example: Usage Billing with Free Tier and Cap

Suppose a service charges based on usage units per billing period:

- First 100 units are free.
- Each unit above the free allowance costs 200 VND.
- Total fee never exceeds 10,000 VND.
- Charges apply only to ACTIVE accounts.
- Usage units must be non-negative integers.

Fee function:

\[
billable(u) = \max(0, u - 100)
\]

\[
fee(u) = \min(10.000, 200 \times billable(u))
\]

### 14.1. Regions and Piecewise Segments

| Usage Range u | Formula | Behavior |
|---|---|---|
| 0 to 100 | 0 | Free tier |
| 101 to 149 | 200 × (u − 100) | Linear increase |
| 150 and above | 10,000 | Hits cap |

At 150 units, fee equals 10,000 VND. At 151 units, fee remains 10,000 VND.

### 14.2. Relations to Verify

**MR-01 — Non-decreasing in usage units**

For ACTIVE accounts within the same billing period:

\[
u_1 \le u_2 \Rightarrow fee(u_1) \le fee(u_2)
\]

**MR-02 — Free within allowance**

\[
0 \le u \le 100 \Rightarrow fee(u) = 0
\]

**MR-03 — Increases by unit rate before hitting cap**

For \(100 < u_1 \le u_2 \le 150\):

\[
fee(u_2)-fee(u_1)=200(u_2-u_1)
\]

**MR-04 — Upper bound**

\[
fee(u) \le 10.000
\]

**MR-05 — Saturation beyond cap**

For \(u_1 \ge 150\) and \(u_2 \ge u_1\):

\[
fee(u_2)=fee(u_1)=10.000
\]

**MR-06 — Ineligible accounts**

If policy specifies non-ACTIVE accounts incur no charges, verify outputs match the exact contract representation, such as returning `NOT_ELIGIBLE` or creating no charge record. Do not assume output must be 0 if the API uses a distinct status.

### 14.3. Boundary and Transformation Test Suite

| Test ID | Source Input | Transformed Input | Relation to Verify |
|---|---:|---:|---|
| TC-FEE-01 | 50 | 100 | Both fees equal 0 |
| TC-FEE-02 | 100 | 101 | Fee rises from 0 to 200 |
| TC-FEE-03 | 120 | 130 | Fee increases by 2,000 |
| TC-FEE-04 | 149 | 150 | Fee increases by 200 |
| TC-FEE-05 | 150 | 151 | Fee stays flat at 10,000 |
| TC-FEE-06 | 151 | 200 | Fee never exceeds 10,000 |

These tests simultaneously verify monotonicity, the free-tier threshold, and the cap.

### 14.4. Independent Expected Results

In addition to cross-run relations, verify select concrete values via independent calculation:

- u = 100: fee = 0.
- u = 101: fee = 200.
- u = 120: fee = 4,000.
- u = 150: fee = 10,000.
- u = 200: fee = 10,000.

If you check only relations and both runs share the same bug, tests can still pass. A few independent reference values catch common-mode errors across both outputs.

## 15. Additional Examples by Relation Type

### 15.1. Quantity and Total Price

Rule: fixed unit price, positive integer quantity, no discounts or caps.

MR:

\[
subtotal(q_2) \ge subtotal(q_1), \quad q_2 \ge q_1
\]

If unit price is positive with no line rounding, strict increase can be required when quantity rises.

### 15.2. Distance and Shipping Fee

Rule: fees increase across distance brackets.

- Within one pricing tier, fee stays unchanged.
- Crossing a threshold may increase the fee.
- For unserved regions, the fee formula does not apply.

MRs must respect each region. Do not demand fees increase for every distance increment when the pricing table uses brackets.

### 15.3. Discount Rate and Discount Amount

Rule: fixed discount percentage, no cap.

\[
discount(amount, p) = amount \times p
\]

When `amount` doubles, pre-rounding `discount` also doubles. With a maximum discount cap, proportionality holds only below the cap.

### 15.4. Datasets and Result Counts

Rule: counting records matching a fixed condition.

Adding one matching record without altering existing data must raise `count` by exactly one. Adding a non-matching record leaves `count` unchanged.

These are two separate MRs. Clarify whether filters, deduplication, and pagination interfere.

### 15.5. Remaining Quota

Rule: remaining quota equals allocated quota minus used amount, never below 0.

\[
remaining = \max(0, quota - used)
\]

- Increasing `used` cannot increase `remaining`.
- Increasing `quota` cannot decrease `remaining` if `used` stays constant.
- `remaining` is non-negative.
- When `used` exceeds `quota`, `remaining` stays at 0.

These relations test both downward monotonicity and the lower bound.

## 16. Invalid Relations and Common Sources of Misinterpretation

An MR test can fail due to a software bug, yet it can also fail because the relation was formulated wrongly or the transformation broke necessary conditions.

### 16.1. Changing Multiple Factors Simultaneously

If you raise quantity while simultaneously changing unit price, voucher, and customer tier, you cannot attribute the output change to quantity.

Mitigations:
- Isolate a single variable.
- Or explicitly specify a multivariate transformation and build an MR for the entire combination.
- Verify eligibility before and after transformation.

### 16.2. Crossing Thresholds or Caps

A proportional relation can hold below a cap and fail past it. An increasing relation can turn flat.

Mitigations:
- Define the applicability domain.
- Split MRs piecewise.
- Test boundaries.
- Never extrapolate formulas beyond verified domains.

### 16.3. Data or State Mutating Between Runs

If price tables, exchange rates, quotas, inventory, or account statuses change between two runs, outputs are no longer comparable.

Mitigations:
- Use fixed snapshots or fixtures.
- Log timestamps and config versions.
- Freeze required dependencies.
- Reset state when needed.
- Use fresh equivalent data if the system prohibits reuse.

### 16.4. Arithmetic Precision and Rounding Errors

Multiplication or division can accumulate error. Avoid strict floating-point equality if the contract allows tolerances.

Mitigations:
- Use currency-appropriate data types.
- Compare at specified precision.
- Set grounded tolerances.
- Test rounding rules separately.

### 16.5. MRs Hold Only for Valid Inputs

If a transformation generates out-of-domain data, the relation may lose meaning. For example, raising quantity from 999 to 1,000 when the max limit is 999 tests input validation, not monotonicity inside the valid domain.

Distinguish:
- Relation tests inside the valid domain.
- Rejection tests beyond limits.
- Boundary tests at the maximum value.

## 17. Choosing Representative Source Inputs and Transformations

An MR may hold across many points yet testing only one pair yields limited evidence.

### 17.1. Selecting Points Within Each Region

For each region:
- Pick a point near the start of the region.
- Pick a midpoint in the region.
- Pick a point near the end of the region.
- Pick points just before, at, and just after boundaries.
- Pick points beyond caps or floors if present.

### 17.2. Choosing Transformation Factors

For proportional relations, try:
- k = 2 for doubling.
- k = 3 for tripling.
- Non-integer factors if the data domain permits.
- Factors near 1 to check sensitivity.
- Factors pushing outputs onto thresholds or caps.

Not every factor is valid. If quantity must be an integer, k and the input must yield a valid integer.

### 17.3. Controlled Data Generation

Property-based testing can be combined to generate diverse source inputs and transformations. Each execution must log seeds or concrete data for reproducibility.

Example non-decreasing property:

~~~javascript
for (const x of generatedValidInputs) {
  const larger = transformToLargerValidInput(x);
  const before = calculate(x);
  const after = calculate(larger);

  assert(after >= before);
}
~~~

This is illustrative code. The transform function must ensure the larger input stays within the exact applicability domain while holding other conditions fixed.

## 18. Combining Metamorphic Relations with Other Test Design Techniques

MRs can serve as relational oracles for other test design techniques.

| Technique | How to Combine |
|---|---|
| Equivalence partitioning | Identify partitions where the MR holds vs. partitions with different behavior |
| BVA | Select near-threshold points to verify the MR transitions properly |
| Decision tables | Capture eligibility conditions and exclusion cases |
| State transition | Verify which states permit the MR |
| Pairwise / t-way | Explore config interactions when relations depend on multiple parameters |
| Risk-based testing | Prioritize relations with financial, security, or data integrity impact |
| Property-based testing | Generate diverse inputs and check MRs automatically |
| Regression testing | Retain source–transformed pairs that uncovered bugs |

### 18.1. Combining with Decision Tables

If an MR holds only when the account is ACTIVE and the voucher is valid, a decision table separates:
- ACTIVE + valid voucher.
- ACTIVE + expired voucher.
- LOCKED + valid voucher.
- LOCKED + expired voucher.

Apply the MR strictly to policy-eligible rows.

### 18.2. Combining with State Transitions

A transaction may calculate fees across PENDING, SUCCEEDED, or REFUNDED states. Monotonicity may apply only before the transaction finalizes.

Record pre/post states and avoid comparing two runs across differing states unless the MR explicitly specifies it.

### 18.3. Combining with Risk-Based Testing

Prioritize MRs when:
- Outputs directly impact money or quotas.
- Multiple thresholds and pricing tiers exist.
- Bugs could cause data leaks or authorization flaws.
- Large or high-dimensional data makes concrete oracles hard to build.
- Historical defects involved caps, floors, rounding, or eligibility.

## 19. Reporting and Tracing MR Results

A good report must display source inputs, transformations, applicability conditions, and output relations. Writing simply "MR pass" is insufficient for review.

### 19.1. Reporting Template

| Field | Content |
|---|---|
| MR ID | Metamorphic relation identifier |
| Requirement / Rule ID | Source requirement or rule |
| Function / Feature | Function or feature under test |
| Relation type | Monotonic, proportional, invariant, bounded, piecewise |
| Source input | Initial input |
| Transformation | Applied change |
| Preconditions | Domain and applicability conditions |
| Source output | Output from initial run |
| Follow-up input | Post-transformation input |
| Follow-up output | Output from follow-up run |
| Expected relation | Inequality, ratio, equality, or interval |
| Actual relation | Observed relation |
| Tolerance | Tolerance and justification |
| Result | Pass, fail, blocked, or inconclusive |
| Evidence | Logs, responses, records, and reproduction data |

### 19.2. Result Classification

- **PASS:** both inputs are valid, MR preconditions hold, and the relation is satisfied.
- **FAIL:** applicability conditions are met yet the output relation is violated.
- **BLOCKED:** cannot execute due to environment, dependencies, or data issues.
- **INCONCLUSIVE:** oracle, applicability domain, or output stability remains undetermined.

Never mark FAIL if the transformed input fell outside the MR's applicability domain. That scenario may belong to a separate validation test.

### 19.3. Traceability Links

Link as follows:

\[
Requirement \rightarrow Rule \rightarrow MR \rightarrow Test\ Case \rightarrow Evidence
\]

This chain reveals:
- Why the relation is required.
- Which conditions bound its application.
- Which tests check the relation.
- Which evidence proves the results.
- Which tests must be revisited when rules change.

## 20. Review Checklist for Monotonicity, Proportionality, and Limits

**Relation Definition**
- Is it clearly stated which input changes?
- Are observed output quantities clearly distinguished?
- Does the MR have a mathematical form or verifiable description?
- Are non-decreasing and strictly increasing properly distinguished?
- Are monotonicity and proportionality properly distinguished?

**Applicability Domain**
- Is the valid data domain documented?
- Are other variables held fixed?
- Are eligibility, state, and configuration conditions clear?
- Are thresholds, caps, floors, and piecewise rules specified?
- Are inapplicable cases represented separately where needed?

**Precision**
- Are rounding rules and units clear?
- Is any tolerance well-grounded?
- Is there risk of overflow or precision loss?
- Do compared values come from the same source and timestamp?

**Execution and Traceability**
- Are concrete source and transformed inputs present?
- Is an expected relation specified for each pair or sequence?
- Are points just below, at, and just above thresholds tested?
- Is evidence preserved for both outputs?
- Are MR ID, Rule ID, Test Case ID, and Evidence linked?
- Are inconclusive or blocked outcomes distinguished from fail?

## 21. Conclusion

Monotonicity, proportionality, and applicability limits are crucial metamorphic relation forms for verifying how outputs react to input changes. Monotonicity defines direction of change; proportionality defines scaling by factor; invariants describe what stays unchanged; floors, caps, and piecewise rules define regions where outputs are constrained.

These relations are valid only when applicability domains and preconditions are clearly stated. Testers must distinguish input from output metrics, keep other factors stable, identify thresholds and eligibility rules, and handle rounding and units accurately. When every MR has an ID, transformation, expected relation, evidence, and links to business rules, teams can test broad scenarios without precomputing every specific output while avoiding extrapolating rules beyond where they genuinely hold.
