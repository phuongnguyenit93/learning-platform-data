# Tolerances, Arithmetic Precision, and Acceptance Criteria

Numeric results in a system can be wrong even when the business formula looks right. Causes can stem from computer number representation, finite precision, rounding, calculation order, or result comparison methods. When designing tests, clearly determine **which value is expected, which unit and precision apply, what maximum deviation is acceptable, and how pass or fail is evaluated**.

Within `VALIDATION_TESTING_TEST_DESIGN`, expected results must translate business rules into verifiable and traceable criteria. For numeric results, those criteria may be exact equality, equality after rounding to a number of digits, falling within an allowed interval, or satisfying a mathematical relation. Do not pick tolerances just to make test cases pass easily; tolerances must come from confirmed requirements, data contracts, business regulations, or measurement characteristics.

## 1. Distinguishing Precision, Accuracy, and Error

Three concepts are often conflated:

- **Arithmetic precision (*precision*):** the level of detail to which a value is represented or computed, typically related to significant digits, decimal places, or data type width.
- **Accuracy (*accuracy*):** how close a result is to the true reference value as defined by the problem.
- **Error (*error*):** the difference between the obtained result and the reference value. Error may arise from representation, algorithms, input data, measurement, or rounding methods.

A result with many digits does not mean it is right. For example, displaying `0.3333333333` does not prove high calculation accuracy if input data is defined to only two decimal places or the reference formula is wrong. Conversely, a monetary amount displayed as `12,500 VND` can be completely right if business rules specify rounding to whole VND.

Before designing test cases, clarify what the number represents: currency, ratio, quantity, score, duration, distance, or measurement result. The same deviation might be acceptable for an approximate measurement yet unacceptable for record counts or payable amounts.

## 2. Common Sources of Error

### Finite Number Representation

Computers store only a finite number of bits. Many decimals finite in ordinary notation have no finite binary representation. Therefore, *floating point* types may store a value very close to the entered number instead of exact precision.

Illustrative example:

```python
0.1 + 0.2 == 0.3
# May evaluate to False with binary floating-point numbers
```

Addition may produce a value that displays close to `0.3`, yet exact equality fails because stored values have tiny discrepancies. This is not necessarily an addition bug; it is a property of finite number representation.

When testing, know whether the data contract uses integers, exact decimals (*decimal/fixed-point*), or floating point. Do not apply a single comparison method to all numeric types.

### Rounding and Truncation

When a result's digits exceed specified precision, the system must handle the remainder. Common approaches include:

- **Round to nearest:** pick the nearest value per published rounding rule.
- **Round half-up (*half-up*):** at exact halfway points, round away from zero per common convention for positive numbers; negative-number handling must be explicitly stated.
- **Round half-to-even (*half-even*):** at exact halfway points, choose the result with an even last digit to reduce bias across repeated operations.
- **Truncation (*truncation*):** drop digits beyond the target precision without rounding.
- **Round up or round down:** choose direction per defined business or safety rules.

For example, when keeping two decimal places, `2.345` becomes `2.35` under half-up yet `2.34` under half-even. For negative numbers, results also depend on whether rounding moves toward zero or away from zero. Therefore, merely writing "round to two digits" is insufficient for a clear oracle.

### Accumulated Error and Order of Operations

When summing many approximate numbers, small errors in each operation can accumulate. Calculation order can also affect outcomes with floating-point numbers because each step can lose part of the precision.

For example, summing many transactions, computing periodic interest, adding tax components, or averaging large datasets can produce differences between:

- Summing all values first and then rounding.
- Rounding each line item and then summing rounded lines.
- Computing per group, rounding per group, and summing group totals.

These methods do not always yield the same result. Test cases must reflect the exact business rule regarding rounding points and aggregation order.

### Overflow, Underflow, and Invalid Value Domains

Numeric types have representation limits. Values too large can cause *overflow*; values too small can round to 0 or lose precision (*underflow*). Some operations also produce non-finite values like `NaN` or infinity, or undefined results like division by zero.

Consider these cases when inputs can approach type limits, when data arrives from external systems, or when calculations can amplify values. Expected results must specify whether the system rejects, reports an error, clamps values, or handles them under another policy.

### Wrong Units or Wrong Ratios

A calculation can be arithmetically accurate yet business-incorrect if units or ratios are confused. Example:

- Using `5` instead of `5%` or vice versa.
- Adding a value in milliseconds to a value in seconds without unit conversion.
- Confusing currencies or decimal places across different currencies.
- Applying a percentage to pre-discount price when rules require applying to post-discount price.

Therefore, test data and expected results should state units, currency, calculation base, and conversion rules. Comparing two numbers without confirming units can lead to wrong conclusions.

## 3. Choosing Numeric Comparison Methods

Not every numeric result needs a tolerance. Choose comparison methods based on the value's meaning and the feature contract.

### Exact Equality Comparison

Exact equality fits when the domain is represented exactly and business rules require full exactness, for example:

- Integer product quantities.
- Created record counts.
- Identifiers or status codes with numeric representations.
- Monetary amounts stored in smallest units or decimal types with defined scale and rounding rules.

Do not use approximate comparison to mask discrepancies on values that must be exact. If quantity is `3`, a result of `2.999999` cannot be considered passing merely because the difference is small.

### Comparison After Quantization or Rounding

If the contract requires rounding to a specific scale, apply that exact rule before comparing. *Scale* is the number of digits retained to the right of the decimal point; *precision* in decimal types typically describes total allowed digits.

For example, if invoices store amounts to two decimal places using half-up, the reference result must be rounded with the same rule before comparing. Test both values right at halfway points and values immediately on either side.

Do not arbitrarily round both actual and expected results during comparison if the contract requires checking unrounded values. Clearly identify whether the system must round during calculation, at storage, at display, or only during report export.

### Comparison with Absolute Tolerance

*Absolute tolerance* is the maximum allowed deviation in the quantity's unit:

\[
|x_{actual}-x_{expected}| \leq \varepsilon_{abs}
\]

For example, a temperature measurement with expected result `25.0 °C` and absolute tolerance `0.2 °C` passes when the result lies between `24.8 °C` and `25.2 °C`, if both endpoints are inclusive. Tolerance must share the same unit as the quantity and be confirmed from requirements or measurement specs.

### Comparison with Relative Tolerance

*Relative tolerance* evaluates deviation relative to the magnitude of the reference value:

\[
\frac{|x_{actual}-x_{expected}|}{|x_{expected}|} \leq \varepsilon_{rel}
\]

This is helpful when result magnitudes vary widely. For instance, a `0.01` deviation may be significant for expected `0.02` yet negligible for `10,000`. However, the formula is unsuitable when the reference value is 0 or very close to 0; in that case, an absolute tolerance or special rule is needed.

### Combining Absolute and Relative Tolerances

For some floating-point calculations, a combined acceptance condition can be specified:

\[
|x_{actual}-x_{expected}| \leq
\max(\varepsilon_{abs},\;\varepsilon_{rel}\cdot|x_{expected}|)
\]

Absolute tolerance handles the region near 0; relative tolerance scales acceptance with result magnitude. This is a technical comparison pattern, not a default numeric value for all products. Values `ε_abs` and `ε_rel` must be determined from algorithm characteristics and business requirements.

### Comparison by Interval or Invariants

Some results are specified as acceptable intervals, such as processing time from 0 to 2 seconds, or error rates not exceeding a threshold. In those cases, check the interval condition and endpoint inclusivity directly.

For approximate algorithms, additional invariants may need verification rather than comparing against a single number. For example, sum of weights must equal 1 within defined tolerance; probabilities are non-negative; quantities are non-negative; or sorted output preserves the input element set. These invariants provide complementary evidence of result validity.

## 4. Defining Acceptance Criteria Before Writing Test Cases

An acceptance condition for numeric results must describe at minimum:

1. **Reference value or formula:** which source determines the right result?
2. **Type and value domain:** integer, decimal, floating point; what are minimum and maximum limits?
3. **Units and scale:** VND, percent, seconds, meters; how many digits are retained?
4. **Rounding rules:** which method, applied at which step, and how are negative numbers handled?
5. **Comparison method:** exact equality, after rounding, by interval, absolute, relative, or combined tolerance?
6. **Acceptance boundaries:** is a deviation exactly equal to the tolerance accepted?
7. **Special cases:** how are 0, negative, very large, very small, non-finite, or missing values handled?
8. **Business impact:** how is the value stored, displayed, further computed, or sent to other systems?

Example of a sufficiently clear criterion:

> Service fee is calculated as 2.5% of post-discount merchandise value. Calculation uses decimal; total fee is rounded half-up to whole VND after computing across the entire invoice. Stored and returned values must equal the exact rounded VND amount. If input value is negative or exceeds configured limits, the system rejects and records no fee.

This criterion identifies calculation base, rate, numeric type, rounding timing, scale, and out-of-domain input handling. In real systems, configured limits and rounding rules must reference approved requirements or decisions.

## 5. Example: Testing Fee Calculation and Rounding

Suppose a service charges a fee of 2.5% on merchandise value. For illustration, confirmed rules specify exact decimal arithmetic and half-up rounding to whole VND after calculating total invoice fee. Fee is calculated by:

\[
fee = round_{half\text{-}up}(subtotal \times 0.025,\; 0\text{ decimal places})
\]

With `subtotal = 100,000 VND`, pre-rounding fee is `2,500 VND`; post-rounding result remains `2,500 VND`. To verify rounding rules, add values producing fractional parts, e.g., `subtotal = 100,020 VND`, pre-rounding fee is `2,500.5 VND`; under half-up assumption, result is `2,501 VND`.

### Illustrative Test Cases

| ID | Input | Expected | Objective |
|---|---:|---:|---|
| FEE-01 | `100000` VND | Fee `2500` VND | Verify basic calculation |
| FEE-02 | `100020` VND | Fee `2501` VND | Verify exact halfway point under half-up |
| FEE-03 | `100019` VND | Fee `2500` VND | Verify just below round-up point |
| FEE-04 | `100021` VND | Fee `2501` VND | Verify just above round-up point |
| FEE-05 | `0` VND | Fee `0` VND if zero value is allowed | Verify zero value |
| FEE-06 | `-100000` VND | Reject; record no fee | Verify invalid input domain per assumption |

Values in the table follow the hypothetical rule stated above. If business logic rounds per line instead of per invoice, outcomes can differ. In that case, create dedicated multi-line test cases to verify rounding points and aggregation.

### Distinguishing Line-Level Rounding from Total Rounding

Suppose an invoice has three lines, each with a pre-rounding fee of `0.5 VND`. Rounding each line half-up to whole VND turns each line into `1 VND`, totaling `3 VND`. Summing first and then rounding gives total fee `1.5 VND`, yielding `2 VND` under half-up. This discrepancy is not a random rounding bug; it arises from two different business rules.

Therefore, test cases must specify:

- Whether calculation applies per line, per group, or across the whole invoice.
- Rounding timing and retained decimal places.
- How rounded values are summed.
- Allocation rule for remainder differences if line sums must match invoice totals.

## 6. Designing Test Data for Error and Precision

Do not pick only a typical value. Datasets should include cases that expose discrepancies at critical positions in the numeric domain.

### Data Groups to Consider

| Group | Example | Defects Detectable |
|---|---|---|
| Typical value | A number in the middle of the valid domain | Wrong formula or basic unit error |
| Zero | `0`, `0.0` | Division by zero, special branches, undefined relative comparisons |
| Negative value | `-1`, `-0.01` | Sign handling, rounding negative numbers, invalid data domain |
| Boundary values | Just below, at, and just above limits | `<`/`<=` conditions, wrong scale, or wrong limits |
| Rounding midpoints | `x.xx5` at the retained scale | Differences between half-up, half-even, and truncation |
| Very large values | Near type limits or business limits | Overflow, loss of significant digits, exceeding limits |
| Very small values | Near resolution or zero threshold | Underflow, loss of precision, rounding to zero |
| Many consecutive operations | Summing many lines, multi-period interest | Accumulated error and inconsistent rounding points |
| Different operation orders | Summing in different orders or groupings | Discrepancies from finite precision or aggregation logic |
| Non-finite or malformed inputs | `NaN`, infinity, non-numeric strings | Missing validation and unsafe error handling |

Not every system accepts all value groups. Include cases within scope when data types and input contracts allow them, or when verifying that the system rejects them.

### Testing Multiple Magnitudes

For floating-point algorithms, test values across multiple orders of magnitude: near 0, ordinary scale, and near limits. A fixed absolute tolerance can be too tight in large regions or too loose in small regions. Conversely, using only relative tolerance can handle regions near 0 poorly.

If the system produces outputs near 0, define a business-meaningful absolute threshold. If outputs span multiple orders of magnitude, consider combined absolute and relative criteria. For quantities with units, always record tolerances with units to prevent confusion.

### Testing Iterative Calculations and Stability

For sums, averages, compound interest, allocations, or iterative algorithms, test small step counts, large step counts, and data spanning different magnitudes. Compare results against higher-precision reference calculations or approved invariants.

Do not reuse the product's own calculation function as the sole oracle. If both the system and test oracle share the same formula or rounding bug, tests may pass despite wrong results. Produce independent reference results, use pre-computed verified data, or cross-check against a trustworthy standard source.

## 7. Writing Expected Results and Oracles for Numeric Values

Expected results must express verification criteria clearly. Useful phrasings include:

- "Returned value equals exactly `2501` VND after applying half-up rounding to whole VND."
- "Absolute deviation between actual and reference result does not exceed `0.2 °C`; both endpoints are inclusive."
- "Relative deviation does not exceed `0.1%` when reference value is non-zero; when reference value is 0, absolute deviation does not exceed the specified threshold."
- "Total quantity after allocation equals exact input quantity; no units are created or lost."
- "If input is outside the allowed domain, the system returns a validation error and persists no partial changes."

### Result Validation Sources

An oracle (*test oracle*) is the source or method used to determine which result is right. For numeric problems, oracles can be:

- Approved business formulas and independently calculated golden datasets.
- Reference calculations using decimal types or higher precision.
- Result tables confirmed by the business owner.
- Measurement specifications or error limits defined by hardware, algorithms, or contracts.
- Mathematical invariants and value-domain conditions verifiable independently.

An oracle must be independent enough to have the power to catch bugs in the software under test. For complex algorithms, multiple oracles can be combined: comparing against golden data on selected cases, checking invariants across broad datasets, and checking consistency under input variations.

## 8. Test Case Template for Numeric Results

| Field | Content to Record |
|---|---|
| ID and source requirement | Test case ID and link to business rule |
| Quantity | Value name, unit, and business meaning |
| Data type | Integer, decimal, floating point, or measurement type |
| Preconditions | Configuration, rates, source data, and related state |
| Inputs | Concrete values, magnitude, scale, and sign |
| Reference formula | Independent calculation method or oracle source |
| Rounding rule | Method, scale, and timing of application |
| Acceptance condition | Exact comparison, interval, tolerance, or invariant |
| Execution steps | Operations and calculation sequence to run |
| Expected results | Value, unit, acceptance interval, and data impacts |
| Evidence | Inputs, full-precision outputs, logs, records, and configurations |

Example of recording acceptance conditions:

```text
ID: CALC-014
Requirement: FEE-RULE-02
Quantity: Service fee (VND)
Data type: Decimal
Input: Post-discount merchandise value = 100020 VND
Reference formula: subtotal * 0.025
Rounding rule: Half-up to 0 decimal places, applied across entire invoice
Expected result: 2501 VND
Acceptance condition: Exact equality 2501 VND
Evidence: Input, pre-rounding fee, post-rounding fee, and invoice record
```

For approximate problems, replace the condition with approved tolerances, e.g., `absolute_error <= 0.2 °C`. Explicitly state whether comparison includes boundary points.

## 9. Traceability and Risk-Based Prioritization

Numeric results often involve multiple rules: calculation formula, scale, rounding, limits, and display format. Traceability tables need to link those rules to specific test cases.

| Source Rule | Aspect to Verify | Illustrative Test Case | Evidence |
|---|---|---|---|
| Fee equals 2.5% of post-discount value | Formula and calculation base | FEE-01 | Input, pre-/post-rounding values |
| Half-up rounding to whole VND | Midpoint and both sides of midpoint | FEE-02, FEE-03, FEE-04 | Decimal inputs and results |
| Merchandise value non-negative | Input domain | FEE-05, FEE-06 | Validation response and stored state |
| Measurement deviation within limit | Tolerance and boundary points | Measurement threshold test group | Reference value, actual, deviation, and unit |

Prioritize testing by defect impact and likelihood. Discrepancies in payment amounts, taxes, balances, limits, or resource allocations typically carry high impact. Small errors in measurement outputs can be especially critical if the system controls hardware or makes safety decisions. Also consider detectability: a silent discrepancy accumulating across many transactions can be harder to spot than an immediate display bug.

For high-risk areas, prioritize checking:

- Rounding points and multi-line aggregation methods.
- Values close to acceptance thresholds.
- Negative, zero, very large, or very small values if within input domain.
- Consistency among computed, stored, returned, and displayed values.
- Repeatability, retries, and consistency after repeated processing.
- Discrepancies between systems when passing numbers via APIs, databases, or exchange files.

## 10. Common Mistakes

- **Exact equality on floating-point numbers.** Values can differ in tiny representation bits even though intended mathematical results match.
- **Setting arbitrary tolerances.** Overly wide tolerances hide bugs; overly narrow tolerances cause false failures. Acceptance levels must have clear provenance.
- **Testing only typical values.** Skipping zero, negatives, rounding points, boundaries, and multiple magnitudes.
- **Not specifying rounding method.** The same value yields different results under half-up, half-even, or truncation.
- **Rounding at the wrong step.** Rounding per line instead of total, or vice versa, changes business outcomes.
- **Omitting units and scale.** Two numbers with identical digits can represent different quantities.
- **Using the same logic to compute the oracle.** Product bugs can repeat in the reference result and go undetected.
- **Checking only displayed numbers.** Stored values or values sent to other services may differ from UI values.
- **Failing to define inclusive vs. exclusive boundaries.** `<=` and `<` produce different results right at the threshold.

## 11. Self-Review Before Accepting Numeric Results

Before marking a numeric test case as passed, confirm:

- Reference values come from reliable requirements, formulas, or oracles.
- Numeric type, unit, scale, and value domain are defined.
- Rounding rules and rounding timing are explicitly stated.
- Comparison method fits the business meaning of the quantity.
- Tolerances are grounded, carry the right units, and clarify boundary points.
- Zero, negative, boundary, rounding midpoint, and multi-magnitude values are considered where appropriate.
- Results are checked in all necessary places: calculation, storage, response, and display.
- Evidence is detailed enough to reproduce and explain the conclusion.
- Test cases link back to corresponding rules and risks.

A numeric result can only be evaluated fairly when acceptance criteria are defined upfront and observable. Clearly documenting precision, tolerances, units, and rounding rules helps the test team distinguish genuine defects from valid representation differences, while catching business discrepancies that could affect system data and decisions.
