# Checking Numeric Accuracy and Tolerance with BigDecimal

## Learning Objectives

In the **Implementation with Java** chapter of the **DATA_QUALITY** service, learners practice evaluating data across **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, rather than format checks alone. This lesson focuses on measuring **numeric value accuracy** when reconciling a source against reference data, while clarifying precision/scale/rounding risks and tolerance-acceptance decisions.

After this lesson, learners can:

1. Explain why `double`/`float` are unsuitable as a source of truth for monetary values requiring exact reconciliation.
2. Construct `BigDecimal` from canonical decimal strings, avoiding converting through `double` before creating `BigDecimal`.
3. Distinguish `BigDecimal.equals` from `compareTo`, **precision**, **scale**, unscaled value, and canonical formatting.
4. Validate format, fractional digits, range, currency, and metadata **before** comparing numbers.
5. Use `setScale(2, RoundingMode.UNNECESSARY)` to verify a number can be represented exactly to two decimal places without silently rounding invalid inputs.
6. Compute `signedDelta`, `absoluteDelta`, and absolute/relative tolerances using exact decimal arithmetic.
7. Apply a sample policy: **PREVIEW** allows \(\max(0.01,|expected|\times 0.001)\) USD, while **SETTLEMENT** requires exact match; understand these thresholds are simulated data.
8. Apply the comparison \(\lvert actual-expected\rvert\le tolerance\) **inclusively at the boundary**, without rounding deltas prior to deciding.
9. Distinguish **`PASS_EXACT`**, **`PASS_WITHIN_TOLERANCE`**, **`FAIL_OUTSIDE_TOLERANCE`**, invalid inputs, missing reference sources, and non-FINAL evidence.
10. Handle negative numbers, zero, very large numbers, extra trailing zeros, NaN, exponents, decimal commas, and mismatched currency units.
11. Write a **standalone Java 17** program and **PostgreSQL `NUMERIC`** queries using the same **40 fixtures** and identical rule precedence, complete with **golden assertions**.
12. Build metrics, runbooks, gates, data profiling, and boundary tests so checker inaccuracy is never disguised as passing data.

## 1. Why Is Arithmetic a Data Quality Problem?

A value that parses into a number **is not necessarily accurate**. In financial data, item quantities, exchange rates, and aggregates, a tiny discrepancy can skew reports, breach limits, or break reconciliation:

- An original order is `100.00 USD`, yet the system receives `100.11 USD`.
- A producer sends `"1.009"` for an amount field permitted only two decimal places.
- Two sources both report `100.00`, yet one unit is USD and the other is EUR.
- The customer/report reference table is incomplete; no same-as-of reference value exists.
- A developer computes `0.1 + 0.2` in binary floating point and sees `0.30000000000000004`.
- An engineer rounds input to two decimals, turning an actual error `1.009` into `1.01` and marking it valid.

**Core rule:** accuracy is never just `abs(a-b)`. It requires **matching quantity, unit, grain, timestamp, and reference snapshot version**, followed by an approved tolerance policy.

### 1.1. Four Layers That Must Not Be Equated

| Layer | Question | Result |
|---|---|---|
| **Parse/validity** | Is the decimal string valid with proper scale/precision? | `VALID` or `INVALID_DECIMAL/SCALE/RANGE` |
| **Reference completeness/finality** | Is there a snapshot/ledger at the right time that is FINAL? | `FINAL`, `PENDING`, `UNAVAILABLE` |
| **Numerical accuracy** | Is the difference within the purpose's threshold? | `EXACT`, `WITHIN_TOLERANCE`, `OUTSIDE_TOLERANCE` |
| **Publication/risk gate** | May consumers use a record that is only "within tolerance"? | `ALLOW`, `HOLD`, `REVIEW` per policy |

A **`PASS_WITHIN_TOLERANCE`** record still differs from exact accuracy. Never alter raw values, overwrite actual with expected, include it in an "exact match" table, or assume every consumer may publish it automatically.

### 1.2. How Do the Six `DATA_QUALITY` Dimensions Relate?

| Dimension | Example in Numeric Reconciliation |
|---|---|
| Completeness | Is actual amount present? Is expected/source reference present? |
| Validity | Valid decimal format, precision/scale, and currency code? |
| Accuracy | Do expected and actual match or stay within a justified tolerance? |
| Consistency | Matching currency, unit, sign convention, and business status? |
| Uniqueness | No double-counting of the same invoice/payment event/revision? |
| Timeliness | Was the source ledger FINAL at cutoff; any late corrections? |

Even a numeric `PASS_EXACT` on one snapshot does not imply the remaining dimensions PASS. For example, a duplicated payment row can have the exact right amount on each row while inflating total revenue.

## 2. Problems with `float`/`double` in Monetary Reconciliation

### 2.1. Inexact Binary Representation for Many Decimals

IEEE 754 binary floating point cannot represent many decimal fractions such as `0.1` exactly. Computing:

~~~java
double x = 0.1 + 0.2;
System.out.println(x); // often prints: 0.30000000000000004
System.out.println(x == 0.3); // false
~~~

does not prove a real monetary transaction was off by `0.00000000000000004 USD`; it proves **the representation mechanism** introduced a representation error when computing with `double`.

A threshold check using `double` can fail right at the **tolerance boundary**, where a tiny epsilon flips the decision.

### 2.2. Where Should `BigDecimal` Be Constructed From?

~~~java
import java.math.BigDecimal;

BigDecimal good = new BigDecimal("0.1");
BigDecimal alsoGood = BigDecimal.valueOf(0.1);
BigDecimal bad = new BigDecimal(0.1);

System.out.println(good.toPlainString());   // 0.1
System.out.println(alsoGood.toPlainString());// 0.1
System.out.println(bad.toPlainString());    // longer than 0.1
~~~

- `new BigDecimal("0.1")` preserves **exact decimal text**.
- `BigDecimal.valueOf(0.1)` uses the string representation of the passed `double`, typically yielding `0.1`; it **cannot recover** the original value if earlier `double` arithmetic already introduced rounding errors.
- `new BigDecimal(0.1)` captures the exact binary `double` value present—**not** the intended decimal `0.1`.
- For financial sources, prefer reading **strings from JSON/CSV/SQL `DECIMAL`**, or versioned integer minor units; avoid passing through `float`.
- If a producer already emitted rounded/corrupted `double` numbers, converting them to `BigDecimal` **cannot restore provenance**. Reconcile against the source-of-truth.

### 2.3. `BigDecimal` Does Not Automatically Guarantee Accurate Data

`BigDecimal` is a decimal arithmetic tool. On its own, it does not know:
- that USD uses scale 2 under this lesson's policy;
- whether the expected ledger is still effective;
- whether field `amount` is actually a discount, rate, or quantity;
- whether a negative sign obeys the refund/reversal contract;
- which tolerance is allowed for each consumer.

Contracts, parsers, policy versions, event IDs, reference snapshots, and quality gates are needed around the arithmetic.

## 3. `BigDecimal`: Unscaled Value, Scale, Precision, and Equality

### 3.1. Exact Decimal Model

A `BigDecimal` represents:

\[
value=unscaledValue\times 10^{-scale}.
\]

Examples:
- `"123.45"` has `unscaled=12345`, `scale=2`, `precision=5`.
- `"123.450"` has `unscaled=123450`, `scale=3`, `precision=6`.
- Those two have the **same mathematical value** yet **different scales**.

Precision is the count of significant digits in the unscaled representation, **not** the allowed digits after the decimal point. In schemas, separate:
- contract `scale` (e.g., USD amount = 2);
- `integer digit / magnitude range`;
- storage/database `precision`;
- rules on trailing zeros and leading plus signs per lexical grammar.

### 3.2. `equals` Differs from `compareTo`

~~~java
BigDecimal a = new BigDecimal("2.0");
BigDecimal b = new BigDecimal("2.00");

System.out.println(a.equals(b));          // false
System.out.println(a.compareTo(b) == 0);  // true
~~~

`equals` checks both numeric value and scale; `compareTo` checks numeric ordering/value. For **numeric value** accuracy checks, use `compareTo` or `subtract`—never `equals` to declare two numbers unequal solely over scale.

**Java collections caveat:** `HashSet<BigDecimal>` uses `equals/hashCode`, whereas `TreeSet<BigDecimal>` uses natural ordering/`compareTo`. Two sets can classify "duplicates" differently if `BigDecimal` scales are unnormalized. Never use `BigDecimal` directly as a business key without canonicalization and a key contract.

### 3.3. `setScale` Does Not Mean Rounding

~~~java
import java.math.RoundingMode;

BigDecimal x = new BigDecimal("2.000");
BigDecimal canonical =
    x.setScale(2, RoundingMode.UNNECESSARY);
System.out.println(canonical.toPlainString()); // 2.00

new BigDecimal("2.005").setScale(
    2, RoundingMode.UNNECESSARY); // throws ArithmeticException
~~~

With `UNNECESSARY`:
- `2.000 → 2.00` is a **lossless re-representation**.
- `2.005` **cannot** shrink to two decimal places without changing value; it must raise **`INVALID_SCALE`**.
- If upstream permits computed amounts with extra digits while the contract output is rounded, use **two separate fields** and record the rounding stage explicitly. Never apply booked-amount policies to quantities or FX rates.

### 3.4. `stripTrailingZeros` and `toPlainString`

`stripTrailingZeros()` drops redundant zeros, yet can produce a negative scale and scientific notation in `toString()`. For currency normalized to `scale=2`, format consistently:

~~~java
BigDecimal normalized =
    new BigDecimal("1000.0")
        .setScale(2, RoundingMode.UNNECESSARY);
System.out.println(normalized.toPlainString()); // 1000.00
~~~

Never rely blindly on `toString` and `stripTrailingZeros` for lexical serialization when downstream expects canonical plain 2-decimal text.

## 4. Types of Numeric Deviations and Tolerance Definitions

### 4.1. Signed Delta and Absolute Delta

Given expected \(e\) and observed \(a\):

\[
\Delta=a-e,
\qquad
d=|\Delta|.
\]

`signedDelta` preserves direction (overage vs. shortage) for root-cause analysis. `absoluteDelta` checks thresholds. Never simply sum signed deltas across records and declare a pass: a `+0.11` error and a `-0.11` error **cancel out in the sum** even though both exceed the per-record threshold.

### 4.2. Absolute Tolerance

For threshold \(T_\mathrm{abs}\ge 0\):

\[
d\le T_{\mathrm{abs}}.
\]

For \(T_\mathrm{abs}=0.01\) USD:
- `e=0.00, a=0.01` → `d=0.01`, meets boundary.
- `e=0.00, a=0.02` → `d=0.02`, exceeds.
- `e=1000.00, a=1000.50` → `d=0.50`, exceeds absolute cap even though relative diff is 0.05%.

Absolute tolerance is easy to interpret in unit terms and protects near `expected=0`, yet can be overly strict when magnitudes span orders of magnitude.

### 4.3. Relative Tolerance

For rate \(r\ge 0\), define:

\[
T_{\mathrm{rel}}=r\,|e|.
\]

For \(r=0.001=0.1\%\):
- `e=100.00` → `Trel=0.10` USD.
- `e=1000.00` → `Trel=1.00` USD.
- `e=−100.00` → `Trel=0.10` USD because \(|e|\) is used.
- `e=0` → `Trel=0`; never divide by `expected=0` to report percentage error.

**Do not** compute `absDelta/expected` directly as the comparison threshold: negative or zero values cause wrong semantics or ZeroDivision; multiply \(|expected|\) and compare `BigDecimal` directly without dividing or rounding before the decision.

### 4.4. Combined Tolerances and Variants

Several policy designs exist:

- **ANY / max threshold:** \(d\le\max(T_\mathrm{abs},r|e|)\). This is **more permissive**, passing if at least one bound holds.
- **ALL / min threshold:** \(d\le\min(T_\mathrm{abs},r|e|)\). Stricter; when `expected=0` and `r>0`, the threshold collapses to `0`.
- **Two independent constraints** also match ALL when bounding the same `d`, though the zero threshold must be explained explicitly.
- **Exact:** \(d=0\), zero tolerance.
- **Asymmetric:** overages and shortages have distinct thresholds if required by business rules.
- **Unit-specific:** tolerances for quantities, FX rates, temperatures, or money have **different units** and must never be shared blindly.

This lesson chooses max-threshold for **PREVIEW** to illustrate boundary logic; it **is not a policy recommendation for real payment transactions**. **SETTLEMENT** uses strict exact match to illustrate hard gates.

### 4.5. Inclusive Boundary Comparisons

When the threshold is `0.10`:
- `d=0.10` → `compareTo(tolerance)<=0`, **`PASS_WITHIN_TOLERANCE`**.
- `d=0.11` → **`FAIL_OUTSIDE_TOLERANCE`**.

Never round tolerance with `setScale(2, HALF_UP)` before deciding, because `Trel` can hold 3, 4, or more significant decimals. For instance, `e=15.00, r=0.001` → `Trel=0.015`; rounding it to `0.02` before comparing would accept `d=0.02` even though **`d > 0.015`**. Policies must compare **unrounded thresholds**, rounding only display fields if needed.

## 5. Illustrative Policy and Responsibility Boundaries

### 5.1. Policy Version and Parameters

| Purpose | Currency | Contract Scale | Absolute Tolerance | Relative Rate | Combination | Business Gate |
|---|---|---:|---:|---:|---|---|
| **PREVIEW** | USD | 2 | 0.01 USD | 0.001 = 0.1% | `max(abs, relative)` | Illustrative reference only |
| **SETTLEMENT** | USD | 2 | 0.00 USD | 0 | exact | Zero discrepancy waived |

- Fixture version: `dq-numeric-policy-v1`; every decision must carry the version.
- Main quantity contract: finite USD amount, absolute magnitude **strictly less than \(10^{18}\) USD**, representable **exactly** at `scale=2`.
- Raw field has plain ASCII decimal lexical grammar: no group separators, optional `+`/`-`, single leading `0` only for zero, decimal point (if any) followed by at least one digit.
- Trailing zeros beyond two places are accepted **only when lossless normalization works**, e.g. `2.000`; `1.009` is invalid.
- Undeclared purposes or currencies must return **`UNSUPPORTED_CURRENCY`/`PURPOSE_UNKNOWN`**, never falling back to USD PREVIEW for VND/EUR.
- USD/VND currency codes are **units**, not mere labels. FX requires as-of rate references, rounding stages, and approval; this lesson performs no implicit conversion.
- `evidence_state` accepts only `FINAL` for numeric verdicts; `PENDING`/`ERROR`/`UNKNOWN` cannot yield PASS.

### 5.2. Fail-Closed Decision Precedence

For each record:
1. If evidence is not `FINAL` → **`EVIDENCE_NOT_FINAL`**.
2. If actual is missing (`NULL`) → **`MISSING_OBSERVED`**.
3. If expected currency differs from observed currency → **`CURRENCY_MISMATCH`**.
4. If currency is unsupported by policy → **`UNSUPPORTED_CURRENCY`**.
5. If purpose lacks a policy → **`PURPOSE_UNKNOWN`**.
6. Validate expected: missing, lexical invalid, invalid scale, out-of-range → corresponding **`REFERENCE_...`**.
7. Validate observed: lexical invalid, invalid scale, out-of-range → corresponding **`OBSERVED_...`**.
8. Compute signed/absolute delta and **unrounded** tolerance, then:
   - `d=0` → **`PASS_EXACT`**;
   - `0<d≤T` → **`PASS_WITHIN_TOLERANCE`**;
   - `d>T` → **`FAIL_OUTSIDE_TOLERANCE`**.

This defines **reason priority** so each record gets one primary disposition. Production may store **multiple simultaneous defects** in an evidence ledger (e.g., currency mismatch and missing reference), while keeping primary decisions deterministic, versioned, and incapable of masking failures into PASS.

### 5.3. Evidence and Decision Authority

A source needs: `event_id, revision, reference_id, source_snapshot_id, reference_snapshot_id, currency, unit, business status, event time/cutoff, policy_version`, and checksum/manifest. If the reference source is not `FINAL` or its timestamp is incompatible, numeric equality may only be **matching the wrong snapshot**—insufficient to clear the data for use.

The `SETTLEMENT` hard gate permits **zero discrepancy** in the fixture. This does not imply all real transactions must match immediately while payments are still pending; business contracts dictate settlement horizons, statuses, and comparison scopes.

## 6. Safe Decimal Parser and Lexical Boundaries

### 6.1. Reading from Canonical Strings Without Locale Guessing

Different sources format numbers differently:
- `1,234.56` in English locales;
- `1.234,56` in some European locales;
- `1 234,56` or space grouping;
- `1.23456E+3` in scientific notation.

Never strip commas or swap dots before verifying currency and source contracts. Locale-formatted inputs must be **normalized in a separate step with source metadata and audit**; this educational parser accepts exact plain ASCII with a decimal dot.

Regex:

~~~text
^[+-]?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?$
~~~

- Optional `+` or `-` sign.
- Integer part starts with `0` **only when equal to zero**, rejecting `05.00`.
- `0`, `0.00`, `-0.00`, `+5.00` are valid.
- `NaN`, `Infinity`, `2e0`, `20,01`, whitespace, and empty strings are **invalid**.
- Raw string length is capped at **48 characters** in the demo to prevent unbounded parsing on malicious input.
- Regex matches **ASCII `[0-9]`** and dot, independent of OS locale decimal separators.

### 6.2. Checking Scale via Lossless Transformation

Pipeline:
1. Check lexical grammar.
2. Parse into `BigDecimal` from the raw string.
3. `setScale(2, UNNECESSARY)`: if rounding would be needed to preserve value → `INVALID_SCALE`.
4. Check `abs(value) < 1000000000000000000`; if exceeded → `OUT_OF_RANGE`.
5. Only when all steps pass does numeric comparison proceed.

Never run `BigDecimal("1.009").setScale(2, HALF_UP)` silently during validation. If the business accepts rounding, implement a **separate calculation rule** with a versioned `RoundingMode`, preserving raw, calculated, and rounded values.

### 6.3. `NaN`/`Infinity`, SQL `NUMERIC`, and JSON

- Java `BigDecimal` does not represent `NaN`/`Infinity` like `Double`; string parsers should return `INVALID_DECIMAL`.
- PostgreSQL `NUMERIC` supports special values depending on feature/version; check lexical syntax **before casting** so the demo rejects `NaN`.
- JSON deserializers may coerce numbers into `double`, losing precision; configure parsers to read decimal text / `BigDecimal` nodes or integer minor units.
- Missing field (`NULL`) differs from literal `"null"`, empty strings, and spaces.
- Store original values encrypted/masked per policy alongside reasons and provenance; never alter raw inputs just to please a parser.

## 7. Tolerance Arithmetic Rules with `BigDecimal`

### 7.1. Complete Formula

For expected `e`, observed `a`, purpose `PREVIEW`:

\[
T(e)=\max(0.01,0.001\times|e|).
\]

\[
\Delta=a-e,\quad d=|\Delta|.
\]

Decision:
- `d==0` numerically: `PASS_EXACT`;
- `0<d<=T`: `PASS_WITHIN_TOLERANCE`;
- `d>T`: `FAIL_OUTSIDE_TOLERANCE`.

`SETTLEMENT` sets `T=0`; every `d>0` yields `FAIL_OUTSIDE_TOLERANCE`.

In Java:

~~~java
BigDecimal expected = new BigDecimal("100.00");
BigDecimal actual = new BigDecimal("100.10");

BigDecimal absoluteDelta =
    actual.subtract(expected).abs();
BigDecimal tolerance =
    new BigDecimal("0.01").max(
        expected.abs().multiply(new BigDecimal("0.001"))
    );

boolean within = absoluteDelta.compareTo(tolerance) <= 0;
// true: 0.10 <= 0.10, no rounding.
~~~

### 7.2. When Expected Is Zero

For `e=0`:
- Relative threshold `r×|e|=0`.
- `max` combination for `PREVIEW` gives tolerance `0.01`.
- Never compute `absDelta.divide(absExpected)` due to division by zero.
- Report `relative_error=NOT_APPLICABLE`, retaining absolute delta and policy.
- If the business forbids any deviation when `e=0`, choose a different policy; **do not reuse the sample `PREVIEW` policy**.

### 7.3. When Expected Is Negative

Use `abs(expected)` for the relative threshold. For `e=−100`, `actual=−100.10` → `d=0.10` and `T=0.10`. Forgetting `abs` yields a negative relative tolerance and nonsensical decisions.

Reports still retain `signedDelta = −0.10` to show actual fell below expected, while `absoluteDelta = 0.10` checks the threshold. Two records with signed deltas `+0.11` and `−0.11` net to `0`, yet both FAIL under `PREVIEW` at `e=100`.

### 7.4. Compare First, Format Later

Never do:

~~~java
// Anti-pattern: altering threshold before comparing.
BigDecimal allowed = expected.abs()
    .multiply(new BigDecimal("0.001"))
    .setScale(2, java.math.RoundingMode.HALF_UP);
~~~

If `Trel=0.015`, `HALF_UP` rounding to `0.02` **widens the threshold** without approval. Right approach: compare raw `BigDecimal` values; round only for display metrics labeled `"rounded view"`, preserving unrounded audit values.

## 8. `RoundingMode` and `MathContext`: Use Intentionally

### 8.1. `HALF_UP`, `HALF_EVEN`, and `UNNECESSARY`

| Input | `setScale(2, mode)` | Result |
|---|---|---|
| `2.005` | `HALF_UP` | `2.01` |
| `2.005` | `HALF_EVEN` | `2.00` |
| `2.015` | `HALF_EVEN` | `2.02` |
| `−2.005` | `HALF_UP` | `−2.01` |
| `−2.005` | `HALF_EVEN` | `−2.00` |
| `2.000` | `UNNECESSARY` | `2.00` |
| `2.005` | `UNNECESSARY` | **`ArithmeticException`** |

All values above construct `BigDecimal` from strings. `HALF_EVEN` applies round-half-to-even at the last retained digit; `HALF_UP` rounds half away from zero. No single `RoundingMode` fits every business; define it at **tax/discount/FX calculation stages** with owner and audit.

### 8.2. Per-Line Rounding Differs from Total Rounding

Two unrounded tax amounts both equal `0.005 USD`:

- `HALF_UP` rounding **per line**: `0.01 + 0.01 = 0.02`.
- Sum first: `0.005 + 0.005 = 0.010`, `HALF_UP` rounding **on total**: `0.01`.

This is not a `BigDecimal` bug; it reflects **two different business rules**. When reconciling, know whether expected was computed line-level or invoice-level. Never widen tolerance to "mask" mismatches caused by differing rounding stages.

### 8.3. `MathContext` Precision Is Not Scale

`MathContext(precision, RoundingMode)` caps **total significant digits across operations**, whereas `setScale` sets digits after the decimal point. Never pass `MathContext(2)` to subtractions when reconciling large monetary amounts: it rounds integer digits too, corrupting deltas.

In this lesson:
- `add/subtract/abs/multiply/max/compareTo` use `BigDecimal` **without a `MathContext`**, keeping exact results for finite inputs.
- Only when computing **display ratios** (involving division) do we specify scale/`RoundingMode`, and display ratios **never** drive `PASS` decisions.
- Never use `doubleValue()` or `longValue()` for money if out of range; `longValueExact()` is only for minor-unit conversion after checking range and scale.

## 9. Golden Dataset: 40 Illustrative Cases

### 9.1. Table Definition and What Is **Not** in the Fixture

The 40 records `T01..T40` are **synthetic reconciliation candidates**, each with:
- unique ID, `expected_text`, `observed_text`;
- expected/observed currency;
- purpose `PREVIEW`/`SETTLEMENT`/`UNKNOWN`;
- `evidence_state` `FINAL`/`PENDING`;
- expected disposition.

No PII, customer names, or card numbers exist. The fixture tests **numeric accuracy/validity**, not expected invoice key coverage or cross-dataset uniqueness; dimensions lacking input data are **`NOT_ASSESSED`**, never auto-PASS.

In the academic policy:
- Only **USD** at `scale=2` is supported.
- Only `FINAL`, properly normalized records compare `d`.
- Valid magnitudes must be strictly less than \(10^{18}\) USD; never cast to `double` or SQL fixed precision that overflows.
- No real FX, capture/refund timestamps, source ledger revisions, or unit conversions appear; production must add them.

### 9.2. Golden Fixture T01–T40

| ID | Expected text | Observed text | Currency ref/obs | Purpose | Evidence | Expected Disposition |
|---|---|---|---|---|---|---|
| T01 | `100.00` | `100.00` | USD/USD | PREVIEW | FINAL | `PASS_EXACT` |
| T02 | `100.00` | `100.10` | USD/USD | PREVIEW | FINAL | `PASS_WITHIN_TOLERANCE` |
| T03 | `100.00` | `100.11` | USD/USD | PREVIEW | FINAL | `FAIL_OUTSIDE_TOLERANCE` |
| T04 | `10.00` | `10.01` | USD/USD | PREVIEW | FINAL | `PASS_WITHIN_TOLERANCE` |
| T05 | `10.00` | `9.98` | USD/USD | PREVIEW | FINAL | `FAIL_OUTSIDE_TOLERANCE` |
| T06 | `0.00` | `0.01` | USD/USD | PREVIEW | FINAL | `PASS_WITHIN_TOLERANCE` |
| T07 | `0.00` | `0.02` | USD/USD | PREVIEW | FINAL | `FAIL_OUTSIDE_TOLERANCE` |
| T08 | `-100.00` | `-100.10` | USD/USD | PREVIEW | FINAL | `PASS_WITHIN_TOLERANCE` |
| T09 | `-100.00` | `-99.89` | USD/USD | PREVIEW | FINAL | `FAIL_OUTSIDE_TOLERANCE` |
| T10 | `1000.00` | `1001.00` | USD/USD | PREVIEW | FINAL | `PASS_WITHIN_TOLERANCE` |
| T11 | `1000.00` | `1001.01` | USD/USD | PREVIEW | FINAL | `FAIL_OUTSIDE_TOLERANCE` |
| T12 | `1.00` | `1.009` | USD/USD | PREVIEW | FINAL | `OBSERVED_INVALID_SCALE` |
| T13 | `20.00` | `NaN` | USD/USD | PREVIEW | FINAL | `OBSERVED_INVALID_DECIMAL` |
| T14 | `30.00` | `NULL` | USD/USD | PREVIEW | FINAL | `MISSING_OBSERVED` |
| T15 | `40.00` | `40.00` | USD/EUR | PREVIEW | FINAL | `CURRENCY_MISMATCH` |
| T16 | `50.00` | `50.00` | USD/USD | PREVIEW | PENDING | `EVIDENCE_NOT_FINAL` |
| T17 | `10.00` | `10.00` | USD/USD | PREVIEW | FINAL | `PASS_EXACT` |
| T18 | `0.00` | `-0.00` | USD/USD | PREVIEW | FINAL | `PASS_EXACT` |
| T19 | `2.00` | `2.000` | USD/USD | PREVIEW | FINAL | `PASS_EXACT` |
| T20 | `20.00` | `20,01` | USD/USD | PREVIEW | FINAL | `OBSERVED_INVALID_DECIMAL` |
| T21 | `12.34` | `12.340` | USD/USD | PREVIEW | FINAL | `PASS_EXACT` |
| T22 | `100.00` | `100.01` | USD/USD | SETTLEMENT | FINAL | `FAIL_OUTSIDE_TOLERANCE` |
| T23 | `100.00` | `100.00` | USD/USD | SETTLEMENT | FINAL | `PASS_EXACT` |
| T24 | `100000000000000000.00` | `100000000000000000.01` | USD/USD | SETTLEMENT | FINAL | `FAIL_OUTSIDE_TOLERANCE` |
| T25 | `1000000000000000000.00` | `1000000000000000000.00` | USD/USD | PREVIEW | FINAL | `REFERENCE_OUT_OF_RANGE` |
| T26 | `20.00` | `" " (1 space)` | USD/USD | PREVIEW | FINAL | `OBSERVED_INVALID_DECIMAL` |
| T27 | `5.00` | `+5.00` | USD/USD | PREVIEW | FINAL | `PASS_EXACT` |
| T28 | `5.00` | `05.00` | USD/USD | PREVIEW | FINAL | `OBSERVED_INVALID_DECIMAL` |
| T29 | `2.00` | `2e0` | USD/USD | PREVIEW | FINAL | `OBSERVED_INVALID_DECIMAL` |
| T30 | `2.00` | `2.00` | VND/VND | PREVIEW | FINAL | `UNSUPPORTED_CURRENCY` |
| T31 | `-0.10` | `-0.00` | USD/USD | PREVIEW | FINAL | `FAIL_OUTSIDE_TOLERANCE` |
| T32 | `4.00` | `4.0000000000` | USD/USD | PREVIEW | FINAL | `PASS_EXACT` |
| T33 | `0.001` | `0.00` | USD/USD | PREVIEW | FINAL | `REFERENCE_INVALID_SCALE` |
| T34 | `300.00` | `299.70` | USD/USD | PREVIEW | FINAL | `PASS_WITHIN_TOLERANCE` |
| T35 | `300.00` | `299.69` | USD/USD | PREVIEW | FINAL | `FAIL_OUTSIDE_TOLERANCE` |
| T36 | `100.00` | `99.90` | USD/USD | PREVIEW | FINAL | `PASS_WITHIN_TOLERANCE` |
| T37 | `NULL` | `10.00` | USD/USD | PREVIEW | FINAL | `REFERENCE_MISSING` |
| T38 | `abc` | `10.00` | USD/USD | PREVIEW | FINAL | `REFERENCE_INVALID_DECIMAL` |
| T39 | `5.00` | `1000000000000000000.00` | USD/USD | PREVIEW | FINAL | `OBSERVED_OUT_OF_RANGE` |
| T40 | `1.00` | `1.00` | USD/USD | UNKNOWN | FINAL | `PURPOSE_UNKNOWN` |

Key groupings:
- **T01/T17/T18/T19/T21/T23/T27/T32:** `PASS_EXACT`, including negative zero, plus sign, and trailing-zero scale.
- **T02/T04/T06/T08/T10/T34/T36:** `PASS_WITHIN_TOLERANCE` right at the boundary.
- **T03/T05/T07/T09/T11/T22/T24/T31/T35:** `FAIL_OUTSIDE_TOLERANCE`.
- **T12/T13/T14/T15/T16/T20/T25/T26/T28/T29/T30/T33/T37/T38/T39/T40:** precondition errors or unevaluable; never merged into `"value mismatch"`.

### 9.3. Golden Totals Across Three Decision Groups

| Group | Records | Classification |
|---|---:|---|
| **`PASS_EXACT`** | **8** | Numerically equal |
| **`PASS_WITHIN_TOLERANCE`** | **7** | Unequal yet within `PREVIEW` policy |
| **`FAIL_OUTSIDE_TOLERANCE`** | **9** | Discrepancy exceeds applicable threshold |
| **Remaining** | **16** | Invalid input, missing, currency mismatch, unsupported policy, PENDING/invalid reference |
| **Total** | **40** | 24 numerically comparable records, 16 ineligible |

The **`15/40` accepted** count is how many records the sample policy accepts, **not** "accuracy of the entire data product" or 100% coverage. Reporting pass rate **only over comparable records** yields `15/24 = 62.5%`, yet you must simultaneously report **comparable coverage = `24/40 = 60%`**; never hide the 16 unevaluable records from dashboards.

### 9.4. Tricky Boundary Details

| Case | e | a | d | T | Expected |
|---|---:|---:|---:|---:|---|
| T02 | 100.00 | 100.10 | 0.10 | 0.10 | WITHIN |
| T03 | 100.00 | 100.11 | 0.11 | 0.10 | OUTSIDE |
| T04 | 10.00 | 10.01 | 0.01 | 0.01 | WITHIN |
| T06 | 0.00 | 0.01 | 0.01 | 0.01 | WITHIN |
| T07 | 0.00 | 0.02 | 0.02 | 0.01 | OUTSIDE |
| T08 | −100.00 | −100.10 | 0.10 | 0.10 | WITHIN |
| T10 | 1000.00 | 1001.00 | 1.00 | 1.00 | WITHIN |
| T11 | 1000.00 | 1001.01 | 1.01 | 1.00 | OUTSIDE |
| T22 | 100.00 | 100.01 | 0.01 | **0.00** | OUTSIDE (SETTLEMENT) |
| T34 | 300.00 | 299.70 | 0.30 | 0.30 | WITHIN |
| T35 | 300.00 | 299.69 | 0.31 | 0.30 | OUTSIDE |
| T36 | 100.00 | 99.90 | 0.10 | 0.10 | WITHIN |

T24 has `expected=100000000000000000.00`, observed `0.01` higher, `SETTLEMENT` → FAIL, even though a misapplied relative `PREVIEW` threshold would be huge. This shows **purpose policy must match before comparing numbers**, rather than routing everything through a `"global tolerance"`.

## 10. Java 17: Checker That Never Rounds Before Comparing

### 10.1. Contract

The Java 17 class below uses the **exact 40 fixtures T01–T40** from table 9.2. It checks ASCII lexicon, scale, range, currency, purpose, and evidence finality **in priority order**, then computes deltas and tolerances with `BigDecimal`. It never uses `double`, never turns invalid `1.009` into `1.01`, never applies `PREVIEW` to `SETTLEMENT`, and never lumps non-comparable cases into `OUTSIDE_TOLERANCE`.

### 10.2. Standalone Java 17 Code

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.regex.Pattern;

public final class BigDecimalQualityToleranceDemo {
    static final String POLICY = "dq-numeric-policy-v1";
    static final Pattern DECIMAL = Pattern.compile(
        "^[+-]?(?:0|[1-9][0-9]*)(?:[.][0-9]+)?$");
    static final BigDecimal LIMIT =
        new BigDecimal("1000000000000000000");
    static final BigDecimal ABS_TOL = new BigDecimal("0.01");
    static final BigDecimal REL = new BigDecimal("0.001");

    record CaseRow(
        String id,String expectedText,String observedText,
        String expectedCurrency,String observedCurrency,
        String purpose,String evidence,String golden
    ) {}

    record Parsed(BigDecimal number,String reason) {
        boolean ok() { return reason==null; }
    }

    record Decision(
        String id,String reason,
        BigDecimal expected,BigDecimal observed,
        BigDecimal signedDelta,BigDecimal absDelta,
        BigDecimal tolerance,String policyVersion
    ) {
        boolean comparable() {
            return reason.equals("PASS_EXACT")
                || reason.equals("PASS_WITHIN_TOLERANCE")
                || reason.equals("FAIL_OUTSIDE_TOLERANCE");
        }
        boolean accepted() {
            return reason.equals("PASS_EXACT")
                || reason.equals("PASS_WITHIN_TOLERANCE");
        }
    }

    static void require(boolean yes,String reason) {
        if (!yes) throw new IllegalStateException(reason);
    }

    static Decision notCompared(CaseRow c,String reason) {
        return new Decision(c.id(),reason,null,null,
            null,null,null,POLICY);
    }

    static Parsed parse(String text,boolean reference) {
        String pre=reference?"REFERENCE_":"OBSERVED_";
        if (text==null) {
            return new Parsed(null,reference
                ?"REFERENCE_MISSING":"MISSING_OBSERVED");
        }
        if (text.length()>48
            || !DECIMAL.matcher(text).matches()) {
            return new Parsed(null,pre+"INVALID_DECIMAL");
        }
        final BigDecimal raw;
        try {
            raw=new BigDecimal(text);
        } catch (NumberFormatException ex) {
            return new Parsed(null,pre+"INVALID_DECIMAL");
        }
        final BigDecimal canonical;
        try {
            canonical=raw.setScale(
                2,RoundingMode.UNNECESSARY);
        } catch (ArithmeticException ex) {
            return new Parsed(null,pre+"INVALID_SCALE");
        }
        if (canonical.abs().compareTo(LIMIT)>=0) {
            return new Parsed(null,pre+"OUT_OF_RANGE");
        }
        return new Parsed(canonical,null);
    }

    static BigDecimal allowed(
        String purpose,BigDecimal expected
    ) {
        if (purpose.equals("SETTLEMENT")) {
            return BigDecimal.ZERO;
        }
        if (purpose.equals("PREVIEW")) {
            return ABS_TOL.max(expected.abs().multiply(REL));
        }
        throw new IllegalArgumentException(
            "Unknown tolerance policy");
    }

    static Decision decide(CaseRow c) {
        if (!"FINAL".equals(c.evidence())) {
            return notCompared(c,"EVIDENCE_NOT_FINAL");
        }
        if (c.observedText()==null) {
            return notCompared(c,"MISSING_OBSERVED");
        }
        if (!Objects.equals(
            c.expectedCurrency(),c.observedCurrency())) {
            return notCompared(c,"CURRENCY_MISMATCH");
        }
        if (!"USD".equals(c.expectedCurrency())) {
            return notCompared(c,"UNSUPPORTED_CURRENCY");
        }
        if (!"PREVIEW".equals(c.purpose())
            && !"SETTLEMENT".equals(c.purpose())) {
            return notCompared(c,"PURPOSE_UNKNOWN");
        }
        Parsed exp=parse(c.expectedText(),true);
        if (!exp.ok()) return notCompared(c,exp.reason());
        Parsed obs=parse(c.observedText(),false);
        if (!obs.ok()) return notCompared(c,obs.reason());

        BigDecimal signed=obs.number().subtract(exp.number());
        BigDecimal absolute=signed.abs();
        BigDecimal tol=allowed(c.purpose(),exp.number());
        String reason;
        if (absolute.compareTo(BigDecimal.ZERO)==0) {
            reason="PASS_EXACT";
        } else if (absolute.compareTo(tol)<=0) {
            reason="PASS_WITHIN_TOLERANCE";
        } else {
            reason="FAIL_OUTSIDE_TOLERANCE";
        }
        return new Decision(
            c.id(),reason,exp.number(),obs.number(),
            signed,absolute,tol,POLICY);
    }

    static List<CaseRow> fixtures() {
        return List.of(
            new CaseRow("T01","100.00","100.00","USD","USD","PREVIEW","FINAL","PASS_EXACT"),
            new CaseRow("T02","100.00","100.10","USD","USD","PREVIEW","FINAL","PASS_WITHIN_TOLERANCE"),
            new CaseRow("T03","100.00","100.11","USD","USD","PREVIEW","FINAL","FAIL_OUTSIDE_TOLERANCE"),
            new CaseRow("T04","10.00","10.01","USD","USD","PREVIEW","FINAL","PASS_WITHIN_TOLERANCE"),
            new CaseRow("T05","10.00","9.98","USD","USD","PREVIEW","FINAL","FAIL_OUTSIDE_TOLERANCE"),
            new CaseRow("T06","0.00","0.01","USD","USD","PREVIEW","FINAL","PASS_WITHIN_TOLERANCE"),
            new CaseRow("T07","0.00","0.02","USD","USD","PREVIEW","FINAL","FAIL_OUTSIDE_TOLERANCE"),
            new CaseRow("T08","-100.00","-100.10","USD","USD","PREVIEW","FINAL","PASS_WITHIN_TOLERANCE"),
            new CaseRow("T09","-100.00","-99.89","USD","USD","PREVIEW","FINAL","FAIL_OUTSIDE_TOLERANCE"),
            new CaseRow("T10","1000.00","1001.00","USD","USD","PREVIEW","FINAL","PASS_WITHIN_TOLERANCE"),
            new CaseRow("T11","1000.00","1001.01","USD","USD","PREVIEW","FINAL","FAIL_OUTSIDE_TOLERANCE"),
            new CaseRow("T12","1.00","1.009","USD","USD","PREVIEW","FINAL","OBSERVED_INVALID_SCALE"),
            new CaseRow("T13","20.00","NaN","USD","USD","PREVIEW","FINAL","OBSERVED_INVALID_DECIMAL"),
            new CaseRow("T14","30.00",null,"USD","USD","PREVIEW","FINAL","MISSING_OBSERVED"),
            new CaseRow("T15","40.00","40.00","USD","EUR","PREVIEW","FINAL","CURRENCY_MISMATCH"),
            new CaseRow("T16","50.00","50.00","USD","USD","PREVIEW","PENDING","EVIDENCE_NOT_FINAL"),
            new CaseRow("T17","10.00","10.00","USD","USD","PREVIEW","FINAL","PASS_EXACT"),
            new CaseRow("T18","0.00","-0.00","USD","USD","PREVIEW","FINAL","PASS_EXACT"),
            new CaseRow("T19","2.00","2.000","USD","USD","PREVIEW","FINAL","PASS_EXACT"),
            new CaseRow("T20","20.00","20,01","USD","USD","PREVIEW","FINAL","OBSERVED_INVALID_DECIMAL"),
            new CaseRow("T21","12.34","12.340","USD","USD","PREVIEW","FINAL","PASS_EXACT"),
            new CaseRow("T22","100.00","100.01","USD","USD","SETTLEMENT","FINAL","FAIL_OUTSIDE_TOLERANCE"),
            new CaseRow("T23","100.00","100.00","USD","USD","SETTLEMENT","FINAL","PASS_EXACT"),
            new CaseRow("T24","100000000000000000.00","100000000000000000.01","USD","USD","SETTLEMENT","FINAL","FAIL_OUTSIDE_TOLERANCE"),
            new CaseRow("T25","1000000000000000000.00","1000000000000000000.00","USD","USD","PREVIEW","FINAL","REFERENCE_OUT_OF_RANGE"),
            new CaseRow("T26","20.00"," ","USD","USD","PREVIEW","FINAL","OBSERVED_INVALID_DECIMAL"),
            new CaseRow("T27","5.00","+5.00","USD","USD","PREVIEW","FINAL","PASS_EXACT"),
            new CaseRow("T28","5.00","05.00","USD","USD","PREVIEW","FINAL","OBSERVED_INVALID_DECIMAL"),
            new CaseRow("T29","2.00","2e0","USD","USD","PREVIEW","FINAL","OBSERVED_INVALID_DECIMAL"),
            new CaseRow("T30","2.00","2.00","VND","VND","PREVIEW","FINAL","UNSUPPORTED_CURRENCY"),
            new CaseRow("T31","-0.10","-0.00","USD","USD","PREVIEW","FINAL","FAIL_OUTSIDE_TOLERANCE"),
            new CaseRow("T32","4.00","4.0000000000","USD","USD","PREVIEW","FINAL","PASS_EXACT"),
            new CaseRow("T33","0.001","0.00","USD","USD","PREVIEW","FINAL","REFERENCE_INVALID_SCALE"),
            new CaseRow("T34","300.00","299.70","USD","USD","PREVIEW","FINAL","PASS_WITHIN_TOLERANCE"),
            new CaseRow("T35","300.00","299.69","USD","USD","PREVIEW","FINAL","FAIL_OUTSIDE_TOLERANCE"),
            new CaseRow("T36","100.00","99.90","USD","USD","PREVIEW","FINAL","PASS_WITHIN_TOLERANCE"),
            new CaseRow("T37",null,"10.00","USD","USD","PREVIEW","FINAL","REFERENCE_MISSING"),
            new CaseRow("T38","abc","10.00","USD","USD","PREVIEW","FINAL","REFERENCE_INVALID_DECIMAL"),
            new CaseRow("T39","5.00","1000000000000000000.00","USD","USD","PREVIEW","FINAL","OBSERVED_OUT_OF_RANGE"),
            new CaseRow("T40","1.00","1.00","USD","USD","UNKNOWN","FINAL","PURPOSE_UNKNOWN")
        );
    }

    static void equalsNumber(
        BigDecimal actual,String expected,String check
    ) {
        require(actual!=null
            && actual.compareTo(new BigDecimal(expected))==0,
            check+": "+actual);
    }

    static Decision find(List<Decision> rows,String id) {
        return rows.stream()
            .filter(d -> d.id().equals(id))
            .findFirst().orElseThrow();
    }

    static void extraProperties(List<Decision> rows) {
        BigDecimal a=new BigDecimal("2.0");
        BigDecimal b=new BigDecimal("2.00");
        require(!a.equals(b) && a.compareTo(b)==0,
            "equals vs compareTo");

        require(new BigDecimal(0.1).compareTo(
            new BigDecimal("0.1"))!=0,
            "double constructor does not mean decimal 0.1");
        require(BigDecimal.valueOf(0.1).compareTo(
            new BigDecimal("0.1"))==0,
            "valueOf uses double string representation");

        equalsNumber(new BigDecimal("0.1")
            .add(new BigDecimal("0.2")),"0.3",
            "Exact decimal arithmetic");
        equalsNumber(parse("2.000",false).number(),
            "2.00","Exact scale reduction");
        require("OBSERVED_INVALID_SCALE".equals(
            parse("1.009",false).reason()),
            "Invalid third fractional digit");

        equalsNumber(
            new BigDecimal("2.005").setScale(
                2,RoundingMode.HALF_UP),
            "2.01","HALF_UP");
        equalsNumber(
            new BigDecimal("2.005").setScale(
                2,RoundingMode.HALF_EVEN),
            "2.00","HALF_EVEN");
        equalsNumber(
            new BigDecimal("-2.005").setScale(
                2,RoundingMode.HALF_UP),
            "-2.01","Negative HALF_UP");

        boolean threw=false;
        try {
            new BigDecimal("2.005").setScale(
                2,RoundingMode.UNNECESSARY);
        } catch (ArithmeticException expected) {
            threw=true;
        }
        require(threw,"UNNECESSARY must reject rounding");

        equalsNumber(find(rows,"T02").absDelta(),
            "0.10","T02 boundary");
        equalsNumber(find(rows,"T02").tolerance(),
            "0.10","T02 tolerance");
        equalsNumber(find(rows,"T03").absDelta(),
            "0.11","T03 exceeds");
        equalsNumber(find(rows,"T06").tolerance(),
            "0.01","Zero expected fallback");
        equalsNumber(find(rows,"T08").tolerance(),
            "0.10","Negative expected uses abs");
        equalsNumber(find(rows,"T24").absDelta(),
            "0.01","High precision cents");
        equalsNumber(find(rows,"T24").tolerance(),
            "0","Settlement no tolerance");

        require(!find(rows,"T16").comparable()
            && !find(rows,"T25").comparable(),
            "Invalid evidence/reference is not numeric FAIL");
    }

    static void golden() {
        List<CaseRow> cases=fixtures();
        require(cases.size()==40,"Expected 40 rows");
        Set<String> seen=new HashSet<>();
        List<Decision> results=new ArrayList<>();
        Map<String,Integer> counts=new HashMap<>();
        for (CaseRow c:cases) {
            require(seen.add(c.id()),"Duplicate case");
            Decision d=decide(c);
            require(c.golden().equals(d.reason()),
                "Mismatch "+c.id()+" expected="+c.golden()
                    +" actual="+d.reason());
            require(d.policyVersion().equals(POLICY),
                "Missing policy version");
            counts.merge(d.reason(),1,Integer::sum);
            results.add(d);
        }

        int exact=counts.getOrDefault("PASS_EXACT",0);
        int within=counts.getOrDefault(
            "PASS_WITHIN_TOLERANCE",0);
        int outside=counts.getOrDefault(
            "FAIL_OUTSIDE_TOLERANCE",0);
        int notCompared=cases.size()-exact-within-outside;
        require(exact==8 && within==7
                && outside==9 && notCompared==16,
            "Golden counts 8/7/9/16");
        int accepted=0,comparable=0;
        for (Decision d:results) {
            if (d.accepted()) accepted++;
            if (d.comparable()) comparable++;
        }
        require(accepted==15 && comparable==24,
            "Expected accepted15/comparable24");
        extraProperties(results);

        List<CaseRow> reversed=new ArrayList<>(cases);
        Collections.reverse(reversed);
        for (CaseRow c:reversed) {
            require(decide(c).reason().equals(c.golden()),
                "Order-dependent decision "+c.id());
        }

        System.out.printf(
            "cases=%d exact=%d within=%d outside=%d "
              +"not_comparable=%d%n",
            cases.size(),exact,within,outside,notCompared);
        System.out.printf(
            "accepted=%d comparable=%d coverage=24/40 "
              +"acceptance_among_comparable=15/24%n",
            accepted,comparable);
        System.out.println("Golden assertions PASS");
    }

    public static void main(String[] args) {
        golden();
    }
}
~~~

### 10.3. Expected Output

~~~text
cases=40 exact=8 within=7 outside=9 not_comparable=16
accepted=15 comparable=24 coverage=24/40 acceptance_among_comparable=15/24
Golden assertions PASS
~~~

This is expected output **from fixture analysis**, not proof the compiler or test suite has been executed. Learners can save the class as `BigDecimalQualityToleranceDemo.java` and run it on Java 17; production requires adding adapters, ledgers, checkpoints, and full reference metadata.

### 10.4. Limitations

- The Java fixture lacks Kafka/REST/database connections, permissions, real source snapshots, or FX.
- Does not verify global uniqueness, timeliness, or full expected-key coverage; those dimensions are **`NOT_ASSESSED`**.
- Never use `PREVIEW` inside `SETTLEMENT`, and never permit publication solely for being within tolerance.
- Never rewrite raw input when parsing invalid strings.
- If scale, currency, or tolerance policy changes, create a new policy version and re-evaluate.
- Under high error volumes, use counters, durable error ledgers, and bounded diagnostic samples rather than keeping every error in a `List`.

## 11. PostgreSQL: Identical Dataset Values with Java

### 11.1. Contract

PostgreSQL 14+ cross-checks Java's calculations. **The 40 `INSERT` rows below match the exact 40 `new CaseRow` entries in section 10's Java class**, without altering the dataset. Queries use `NUMERIC` on strict text inputs to avoid binary floating-point errors; never cast money to `REAL`/`DOUBLE PRECISION`.

Tables and views are **`TEMP` within one session**. Never touch production tables, and never use SQL to mutate raw records. Illustrative SQL code is not proof of live database execution.

### 11.2. Creating the Fixture Table

~~~sql
CREATE TEMP TABLE dq_num_fixture (
    case_id TEXT PRIMARY KEY,
    expected_text TEXT,
    observed_text TEXT,
    expected_currency TEXT NOT NULL,
    observed_currency TEXT NOT NULL,
    purpose TEXT NOT NULL,
    evidence_state TEXT NOT NULL,
    expected_status TEXT NOT NULL
);

INSERT INTO dq_num_fixture (
    case_id,expected_text,observed_text,
    expected_currency,observed_currency,
    purpose,evidence_state,expected_status
)
VALUES
  ('T01', '100.00', '100.00', 'USD', 'USD', 'PREVIEW', 'FINAL', 'PASS_EXACT'),
  ('T02', '100.00', '100.10', 'USD', 'USD', 'PREVIEW', 'FINAL', 'PASS_WITHIN_TOLERANCE'),
  ('T03', '100.00', '100.11', 'USD', 'USD', 'PREVIEW', 'FINAL', 'FAIL_OUTSIDE_TOLERANCE'),
  ('T04', '10.00', '10.01', 'USD', 'USD', 'PREVIEW', 'FINAL', 'PASS_WITHIN_TOLERANCE'),
  ('T05', '10.00', '9.98', 'USD', 'USD', 'PREVIEW', 'FINAL', 'FAIL_OUTSIDE_TOLERANCE'),
  ('T06', '0.00', '0.01', 'USD', 'USD', 'PREVIEW', 'FINAL', 'PASS_WITHIN_TOLERANCE'),
  ('T07', '0.00', '0.02', 'USD', 'USD', 'PREVIEW', 'FINAL', 'FAIL_OUTSIDE_TOLERANCE'),
  ('T08', '-100.00', '-100.10', 'USD', 'USD', 'PREVIEW', 'FINAL', 'PASS_WITHIN_TOLERANCE'),
  ('T09', '-100.00', '-99.89', 'USD', 'USD', 'PREVIEW', 'FINAL', 'FAIL_OUTSIDE_TOLERANCE'),
  ('T10', '1000.00', '1001.00', 'USD', 'USD', 'PREVIEW', 'FINAL', 'PASS_WITHIN_TOLERANCE'),
  ('T11', '1000.00', '1001.01', 'USD', 'USD', 'PREVIEW', 'FINAL', 'FAIL_OUTSIDE_TOLERANCE'),
  ('T12', '1.00', '1.009', 'USD', 'USD', 'PREVIEW', 'FINAL', 'OBSERVED_INVALID_SCALE'),
  ('T13', '20.00', 'NaN', 'USD', 'USD', 'PREVIEW', 'FINAL', 'OBSERVED_INVALID_DECIMAL'),
  ('T14', '30.00', NULL, 'USD', 'USD', 'PREVIEW', 'FINAL', 'MISSING_OBSERVED'),
  ('T15', '40.00', '40.00', 'USD', 'EUR', 'PREVIEW', 'FINAL', 'CURRENCY_MISMATCH'),
  ('T16', '50.00', '50.00', 'USD', 'USD', 'PREVIEW', 'PENDING', 'EVIDENCE_NOT_FINAL'),
  ('T17', '10.00', '10.00', 'USD', 'USD', 'PREVIEW', 'FINAL', 'PASS_EXACT'),
  ('T18', '0.00', '-0.00', 'USD', 'USD', 'PREVIEW', 'FINAL', 'PASS_EXACT'),
  ('T19', '2.00', '2.000', 'USD', 'USD', 'PREVIEW', 'FINAL', 'PASS_EXACT'),
  ('T20', '20.00', '20,01', 'USD', 'USD', 'PREVIEW', 'FINAL', 'OBSERVED_INVALID_DECIMAL'),
  ('T21', '12.34', '12.340', 'USD', 'USD', 'PREVIEW', 'FINAL', 'PASS_EXACT'),
  ('T22', '100.00', '100.01', 'USD', 'USD', 'SETTLEMENT', 'FINAL', 'FAIL_OUTSIDE_TOLERANCE'),
  ('T23', '100.00', '100.00', 'USD', 'USD', 'SETTLEMENT', 'FINAL', 'PASS_EXACT'),
  ('T24', '100000000000000000.00', '100000000000000000.01', 'USD', 'USD', 'SETTLEMENT', 'FINAL', 'FAIL_OUTSIDE_TOLERANCE'),
  ('T25', '1000000000000000000.00', '1000000000000000000.00', 'USD', 'USD', 'PREVIEW', 'FINAL', 'REFERENCE_OUT_OF_RANGE'),
  ('T26', '20.00', ' ', 'USD', 'USD', 'PREVIEW', 'FINAL', 'OBSERVED_INVALID_DECIMAL'),
  ('T27', '5.00', '+5.00', 'USD', 'USD', 'PREVIEW', 'FINAL', 'PASS_EXACT'),
  ('T28', '5.00', '05.00', 'USD', 'USD', 'PREVIEW', 'FINAL', 'OBSERVED_INVALID_DECIMAL'),
  ('T29', '2.00', '2e0', 'USD', 'USD', 'PREVIEW', 'FINAL', 'OBSERVED_INVALID_DECIMAL'),
  ('T30', '2.00', '2.00', 'VND', 'VND', 'PREVIEW', 'FINAL', 'UNSUPPORTED_CURRENCY'),
  ('T31', '-0.10', '-0.00', 'USD', 'USD', 'PREVIEW', 'FINAL', 'FAIL_OUTSIDE_TOLERANCE'),
  ('T32', '4.00', '4.0000000000', 'USD', 'USD', 'PREVIEW', 'FINAL', 'PASS_EXACT'),
  ('T33', '0.001', '0.00', 'USD', 'USD', 'PREVIEW', 'FINAL', 'REFERENCE_INVALID_SCALE'),
  ('T34', '300.00', '299.70', 'USD', 'USD', 'PREVIEW', 'FINAL', 'PASS_WITHIN_TOLERANCE'),
  ('T35', '300.00', '299.69', 'USD', 'USD', 'PREVIEW', 'FINAL', 'FAIL_OUTSIDE_TOLERANCE'),
  ('T36', '100.00', '99.90', 'USD', 'USD', 'PREVIEW', 'FINAL', 'PASS_WITHIN_TOLERANCE'),
  ('T37', NULL, '10.00', 'USD', 'USD', 'PREVIEW', 'FINAL', 'REFERENCE_MISSING'),
  ('T38', 'abc', '10.00', 'USD', 'USD', 'PREVIEW', 'FINAL', 'REFERENCE_INVALID_DECIMAL'),
  ('T39', '5.00', '1000000000000000000.00', 'USD', 'USD', 'PREVIEW', 'FINAL', 'OBSERVED_OUT_OF_RANGE'),
  ('T40', '1.00', '1.00', 'USD', 'USD', 'UNKNOWN', 'FINAL', 'PURPOSE_UNKNOWN');
~~~

Never use `NUMERIC(20,2)` on **input** to detect `INVALID_SCALE`. PostgreSQL may silently round a number like `1.009` when casting to fixed-scale `DECIMAL` before validation catches it. Keep raw text, parse strictly into unconstrained `NUMERIC`, **check scale**, and only then normalize output.

## 12. PostgreSQL: Lexical Guard and Lossless Comparison

### 12.1. Parse Inside `CASE` to Protect Invalid Inputs

~~~sql
CREATE TEMP VIEW dq_num_lexical AS
SELECT
    f.*,
    (
      f.expected_text IS NOT NULL
      AND char_length(f.expected_text)<=48
      AND f.expected_text ~
        '^[+-]?(0|[1-9][0-9]*)([.][0-9]+)?$'
    ) AS expected_lexically_valid,
    (
      f.observed_text IS NOT NULL
      AND char_length(f.observed_text)<=48
      AND f.observed_text ~
        '^[+-]?(0|[1-9][0-9]*)([.][0-9]+)?$'
    ) AS observed_lexically_valid,
    CASE
      WHEN f.expected_text IS NOT NULL
       AND char_length(f.expected_text)<=48
       AND f.expected_text ~
         '^[+-]?(0|[1-9][0-9]*)([.][0-9]+)?$'
      THEN f.expected_text::NUMERIC
      ELSE NULL::NUMERIC
    END AS expected_numeric,
    CASE
      WHEN f.observed_text IS NOT NULL
       AND char_length(f.observed_text)<=48
       AND f.observed_text ~
         '^[+-]?(0|[1-9][0-9]*)([.][0-9]+)?$'
      THEN f.observed_text::NUMERIC
      ELSE NULL::NUMERIC
    END AS observed_numeric
FROM dq_num_fixture AS f;
~~~

A `CASE WHEN` that casts only inside the **regex-matching branch** avoids invoking casts on `NaN, 20,01, 2e0, whitespace`. On real system text inputs, also enforce max payload bytes, trust boundaries, and locale/source normalization contracts.

### 12.2. Computing Deltas and Tolerances Strictly from `NUMERIC`

~~~sql
CREATE TEMP VIEW dq_num_scored AS
SELECT
    l.*,
    l.observed_numeric-l.expected_numeric
      AS signed_delta,
    ABS(l.observed_numeric-l.expected_numeric)
      AS abs_delta,
    CASE
      WHEN l.purpose='SETTLEMENT'
        THEN 0::NUMERIC
      WHEN l.purpose='PREVIEW'
        THEN GREATEST(
           0.01::NUMERIC,
           ABS(l.expected_numeric)*0.001::NUMERIC
        )
      ELSE NULL::NUMERIC
    END AS tolerance
FROM dq_num_lexical AS l;
~~~

- `ABS` on expected supports negative numbers.
- `PREVIEW` via `GREATEST` is an **OR/max** rule, potentially looser than the absolute cap.
- Never use `ROUND(tolerance,2)` inside comparisons.
- Decision never uses `absDelta / expected`, avoiding division by zero.
- Deltas may still be computed temporarily for invalid-scale inputs inside the SQL expression, yet the decision view below **gates validation errors first**. Never export a scored delta from an invalid record as a verified accuracy metric.

### 12.3. Returning Dispositions with Identical Priority to Java

~~~sql
CREATE TEMP VIEW dq_num_decisions AS
SELECT
    s.case_id,
    s.expected_status,
    'dq-numeric-policy-v1'::TEXT AS policy_version,
    s.expected_text,
    s.observed_text,
    s.expected_currency,
    s.observed_currency,
    s.purpose,
    s.evidence_state,
    CASE
      WHEN s.evidence_state<>'FINAL'
        THEN 'EVIDENCE_NOT_FINAL'
      WHEN s.observed_text IS NULL
        THEN 'MISSING_OBSERVED'
      WHEN s.expected_currency
          IS DISTINCT FROM s.observed_currency
        THEN 'CURRENCY_MISMATCH'
      WHEN s.expected_currency<>'USD'
        THEN 'UNSUPPORTED_CURRENCY'
      WHEN s.purpose NOT IN ('PREVIEW','SETTLEMENT')
        THEN 'PURPOSE_UNKNOWN'
      WHEN s.expected_text IS NULL
        THEN 'REFERENCE_MISSING'
      WHEN NOT COALESCE(
          s.expected_lexically_valid,FALSE)
        THEN 'REFERENCE_INVALID_DECIMAL'
      WHEN s.expected_numeric<>
          TRUNC(s.expected_numeric,2)
        THEN 'REFERENCE_INVALID_SCALE'
      WHEN ABS(s.expected_numeric)>=
          1000000000000000000::NUMERIC
        THEN 'REFERENCE_OUT_OF_RANGE'
      WHEN NOT COALESCE(
          s.observed_lexically_valid,FALSE)
        THEN 'OBSERVED_INVALID_DECIMAL'
      WHEN s.observed_numeric<>
          TRUNC(s.observed_numeric,2)
        THEN 'OBSERVED_INVALID_SCALE'
      WHEN ABS(s.observed_numeric)>=
          1000000000000000000::NUMERIC
        THEN 'OBSERVED_OUT_OF_RANGE'
      WHEN s.abs_delta=0
        THEN 'PASS_EXACT'
      WHEN s.abs_delta<=s.tolerance
        THEN 'PASS_WITHIN_TOLERANCE'
      ELSE 'FAIL_OUTSIDE_TOLERANCE'
    END AS actual_status,
    s.signed_delta,
    s.abs_delta,
    s.tolerance
FROM dq_num_scored AS s;
~~~

Note: the magnitude check here is \(|x|<10^{18}\), not PostgreSQL `NUMERIC`'s arbitrary limit. This is an **application contract**, aligned with Java. Never let two runtimes enforce different lengths/caps/ranges while expecting golden parity.

### 12.4. Comparing Expected vs. Actual Per Case

~~~sql
SELECT
    case_id,
    expected_status,
    actual_status,
    signed_delta,
    abs_delta,
    tolerance
FROM dq_num_decisions
WHERE actual_status IS DISTINCT FROM expected_status
ORDER BY case_id;
~~~

Expect **0 rows**. On any mismatch, preserve the golden fixture and inspect lexical grammar, reason precedence, exact range/scale, and tolerance; **never** edit `expected_status` to match buggy code just to turn tests green.

### 12.5. Status Summary

~~~sql
WITH totals AS (
  SELECT
      COUNT(*) AS cases,
      COUNT(*) FILTER (
        WHERE actual_status='PASS_EXACT'
      ) AS exact,
      COUNT(*) FILTER (
        WHERE actual_status='PASS_WITHIN_TOLERANCE'
      ) AS within_tolerance,
      COUNT(*) FILTER (
        WHERE actual_status='FAIL_OUTSIDE_TOLERANCE'
      ) AS outside_tolerance
  FROM dq_num_decisions
)
SELECT
    cases,
    exact,
    within_tolerance,
    outside_tolerance,
    cases-exact-within_tolerance-outside_tolerance
      AS not_comparable,
    (cases=40 AND exact=8 AND within_tolerance=7
      AND outside_tolerance=9
      AND cases-exact-within_tolerance-outside_tolerance=16
    ) AS golden_pass
FROM totals;
~~~

Expect `cases=40, exact=8, within_tolerance=7, outside_tolerance=9, not_comparable=16, golden_pass=TRUE`.

### 12.6. Computing Coverage and Acceptance with Proper Denominators

~~~sql
WITH c AS (
  SELECT
    COUNT(*) AS total,
    COUNT(*) FILTER (
      WHERE actual_status IN (
        'PASS_EXACT',
        'PASS_WITHIN_TOLERANCE',
        'FAIL_OUTSIDE_TOLERANCE'
      )
    ) AS comparable,
    COUNT(*) FILTER (
      WHERE actual_status IN (
        'PASS_EXACT','PASS_WITHIN_TOLERANCE'
      )
    ) AS accepted
  FROM dq_num_decisions
)
SELECT
    total,comparable,accepted,
    (comparable::NUMERIC/NULLIF(total,0))
      AS comparable_coverage,
    (accepted::NUMERIC/NULLIF(comparable,0))
      AS acceptance_among_comparable
FROM c;
~~~

Expect comparable coverage `24/40=0.6` and acceptance among comparable `15/24=0.625`. When denominator=0, return `NULL`/`NOT_APPLICABLE`; never invent fake 0% or 100%.

## 13. SQL/Java Parity: Same Semantics, Not Just Same API Names

### 13.1. Comparison Table

| Java 17 | PostgreSQL | Note |
|---|---|---|
| `new BigDecimal(rawString)` after regex | `raw_text::NUMERIC` after regex | Never double/float |
| `setScale(2,UNNECESSARY)` | `x=TRUNC(x,2)` | Check exactness before casting fixed-scale |
| `abs().compareTo(LIMIT)<0` | `ABS(x)<LIMIT` | Unified range contract |
| `subtract,abs` | `a-e,ABS(a-e)` | Signed and absolute deltas |
| `BigDecimal.max` | `GREATEST(NUMERIC,NUMERIC)` | `PREVIEW` max-threshold |
| `compareTo(tol)<=0` | `abs_delta<=tolerance` | Inclusive threshold |
| `compareTo(ZERO)==0` | `abs_delta=0` | Equal value, not identical lexical text |
| `String.equals` currency / `Objects.equals` | `IS DISTINCT FROM` | Null semantics need clear policy |
| `String.equals("FINAL")` | `evidence_state='FINAL'` | If evidence nullable, SQL needs `COALESCE` or constraints |
| `String.equals` purpose | `purpose IN (...)` | Unknown purpose never falls back |

In the demo, `expected_currency, observed_currency, purpose, evidence_state` are `NOT NULL` in SQL, so `evidence_state<>'FINAL'` matches non-FINAL properly. Production schemas with nullable metadata columns must use `IS DISTINCT FROM 'FINAL'` or check constraints so SQL `UNKNOWN` does not fall through branches.

### 13.2. Why Use `TRUNC` to Check Scale?

If `x=1.009`:
- `TRUNC(1.009,2)=1.00`;
- `x≠TRUNC` ⇒ `INVALID_SCALE`.

If `x=2.000`:
- `TRUNC(2.000,2)=2.00` numerically;
- `x=TRUNC` ⇒ accepted, matching Java `setScale(2,UNNECESSARY)`.

**Never** use `ROUND(x,2)=...` to validate: rounding can fabricate a matching value and slip past checks. When persisting post-validation, you can normalize to numeric scale 2 while preserving raw lineage per contract.

### 13.3. Cross-Test Cases That Must Not Be Omitted

- T02 and T36: touching exact `0.10` boundary from both directions.
- T06/T07: reference `0`, absolute fallback; never divide by `0`.
- T08/T09: negative reference, using `abs(expected)`.
- T12 vs. T19: extra nonzero digit invalid, extra trailing zeros valid.
- T15/T30: currency mismatch differs from unsupported currency.
- T16: source evidence `PENDING`, never numeric PASS.
- T22/T24: strict `SETTLEMENT` even at tiny deltas and huge magnitudes.
- T25/T39: reference vs. observed out-of-range.
- T33/T37/T38: reference source defects.
- T14/T26: missing `NULL` differs from a single space.
- T28/T29: leading zero and scientific notation lexically invalid per policy.
- T40: `UNKNOWN` purpose, never falling back to `PREVIEW`.

## 14. Round at Calculation Time, Never During Validity Checks

### 14.1. Distinguish Raw, Computed, and Booked Amounts

Tax calculation example:
- `quantity=3`, `unit_price=2.005`, `raw_total=6.015` can be a valid **intermediate value** if unit price allows scale 3.
- When producing invoice currency amount, policy may require `raw_total.setScale(2,HALF_EVEN)` or `HALF_UP`.
- When reconciling against a ledger, compare **the booked amount rounded at the exact right stage**.
- If a CSV `booked_amount` contracted for 2 decimals contains `6.015`, that is `INVALID_SCALE`—never turn it into `6.02` and claim the input was untouched.

Do not apply the same regex/scale validator to all intermediate rates and quantities. Schemas and units define appropriate precision/scale.

### 14.2. Example: Per-Line vs. Aggregate Rounding

~~~java
BigDecimal line1 = new BigDecimal("0.005");
BigDecimal line2 = new BigDecimal("0.005");

BigDecimal perLine = line1.setScale(
    2,RoundingMode.HALF_UP).add(
    line2.setScale(2,RoundingMode.HALF_UP));

BigDecimal aggregateThenRound =
    line1.add(line2).setScale(
        2,RoundingMode.HALF_UP);

// perLine=0.02; aggregateThenRound=0.01
~~~

If source and reference use different policies, the `0.01` gap is a **policy incompatibility / root cause** to resolve. Never widen system tolerances just to ignore tax-rounding rule mismatches.

### 14.3. `HALF_EVEN` Is Not `HALF_UP`

- `2.005` → `HALF_EVEN` `2.00`, `HALF_UP` `2.01`.
- `2.015` → `HALF_EVEN` `2.02`, `HALF_UP` `2.02`.
- `−2.005` → `HALF_EVEN` `−2.00`, `HALF_UP` `−2.01`.

Rounding policies must record `stage, input_precision, output_scale, rounding_mode, source_version` and be verified with golden vectors. Never change `RoundingMode` without versioning and restatement.

## 15. Multi-Currency, Scale, and As-Of Time

### 15.1. Never Compare 100 USD with 100 EUR Based on Numeric Equality Alone

T15 has `expectedCurrency` USD and `observedCurrency` EUR: return **`CURRENCY_MISMATCH`**, never `delta=0` as if units matched. To convert currencies, you need:
1. Event/payment timestamp and FX rate reference snapshot.
2. Contracted bid/ask/mid rate selection.
3. Multiplication with sufficient precision, avoiding premature rounding.
4. Defined currency-conversion output scale/rules.
5. Reconciliation of converted amount against target currency/reference.
6. Retained rate source, as-of, version, rounding, actor, and lineage.
7. When rates are unavailable or unfinalized, return `UNKNOWN`/`ERROR`, never a direct mismatch.

### 15.2. VND and Other Quantities

T30 `VND/VND` returns `UNSUPPORTED_CURRENCY` in the demo—**not because `2 VND` is invalid**. Production needs a policy resolver for VND (typically business scale `0`), USD scale `2`, multi-decimal FX rates, quantity step sizes, and diverse units. A well-governed policy captures **`currency`, `amount_type`, `purpose`, `effective_time`, `precision/scale`, `tolerance`, and `risk classification`**.

### 15.3. Timeliness Makes Accuracy Hard to Conclude

Two sources can match numerically yet differ operationally because:
- Expected ledger is not yet `FINAL`;
- Observed reflects a pre-correction transaction;
- Exchange-rate snapshot has the wrong as-of;
- Payment is still `PARTIAL`/`REVERSED`;
- Batch/cutoff windows differ.

Here the issue is not floating-point error, but **reference completeness, timeliness, and context**. Never use `BigDecimal` as an excuse to ignore metadata.

## 16. Computing Accuracy Rates Right: Denominators, Scope, and Unassessed States

### 16.1. Three Distinct Denominators on Dashboards

From the 40 fixtures:

| Metric | Calculation | Value | Interpretation |
|---|---|---:|---|
| `total_records` | Candidate keys count | **40** | Total expected evaluations in fixture |
| `comparable_records` | `EXACT + WITHIN + OUTSIDE` | **24** | Valid evidence and numbers to compare |
| `noncomparable_records` | `Total − comparable` | **16** | Must not be counted as PASS or numeric mismatch |
| `exact_match_count` | `PASS_EXACT` only | **8** | Numerically equal |
| `tolerance_accept_count` | `PASS_WITHIN_TOLERANCE` | **7** | Unequal yet admitted by `PREVIEW` |
| `numeric_fail_count` | `FAIL_OUTSIDE_TOLERANCE` | **9** | Violates policy threshold |
| `accepted_count` | `EXACT + WITHIN` | **15** | Provisionally accepted **in fixture** |
| `comparable_coverage` | `24/40` | **60%** | Share eligible to measure |
| `exact_among_comparable` | `8/24` | **33.333…%** | Exact match share among measured |
| `accepted_among_comparable` | `15/24` | **62.5%** | Accepted across mixed fixture policies |

**Never** call 62.5% "company-wide accuracy" because:
- The lesson mixes `PREVIEW` and `SETTLEMENT` purposes with differing thresholds.
- 16 rows could not be compared numerically.
- Sources, time windows, and customer populations can carry distinct business weights.
- The fixture does not test source event completeness or duplicate transactions.
- Stakeholders may require strict exact pass rates for critical data elements (CDEs).
- One corrupted reference record can affect many real observations beyond this sample.

For any SLO, define population, grain, expected/reference finality, rule version, currency, purpose, and handling of `UNKNOWN`/`NOT_APPLICABLE` before setting targets.

### 16.2. `PENDING` Is Not Zero Errors

T16 has identical expected and observed `50.00`, yet `evidence=PENDING`. Verdict is **`EVIDENCE_NOT_FINAL`**, excluded from `PASS_EXACT`. If a job counts only numeric mismatches among compared rows, T16 produces no mismatch record—which **never** implies quality evaluation PASSED.

A record's absence from a result table has two opposite explanations:
- The source truly lacked the expected event / missing check;
- The evaluator failed to process it due to lag, timeout, or partial input.

You need manifest, window, and evaluation coverage to tell them apart. Accuracy rules evaluate cleanly only when source and reference have complete data at the same cutoff.

### 16.3. Distinguishing Record-Level vs. Aggregate-Level Accuracy

Two records `e=100, a=100.11` and `e=100, a=99.89`:
- Signed deltas: `+0.11` and `−0.11`.
- Sum of signed deltas = `0`.
- Each record has `absolute delta = 0.11 > 0.10` → both FAIL under `PREVIEW`.

Checking only total source vs. total observed allows offsetting errors to produce a **false PASS**. Conversely, businesses often require both **record accuracy** and **aggregate reconciliation**—two separate controls:
1. Per-record rates, mismatch counts, and affected amounts.
2. Aggregate sum/count reconciliation over identical eligible populations.
3. Duplicate-aware idempotency and total matched keys.
4. Reference/version finality.
5. Criticality and publication gates.

### 16.4. Relative Ratio for Reporting Only, Never as Decision Input

A relative reporting field can be defined as:
\[
relative\_error =
\begin{cases}
d/|e|, & |e|>0\\
\mathrm{NOT\_APPLICABLE}, & e=0.
\end{cases}
\]

When dividing in Java:
~~~java
BigDecimal relError = expected.signum()==0
    ? null
    : absoluteDelta.divide(
        expected.abs(),6,RoundingMode.HALF_EVEN);
// relError is for reporting only; decisions use compareTo tolerance.
~~~

Never divide with low scale and use the rounded ratio for decisions. Calling `BigDecimal.divide` without a `RoundingMode` on non-terminating decimals like `1/3` throws `ArithmeticException`; diagnostic ratios must declare precision/rounding, while threshold checks use exact multiplication.

## 17. Reference Quality, Provenance, and Policy-Change Controls

### 17.1. References Are Not Always "Absolute Truth"

A ledger or source-of-truth table can also:
- Miss records due to ingestion lag.
- Have newer unsynced revisions/corrections.
- Contain duplicate event IDs.
- Contain lexically or scale-invalid amounts.
- Use differing currency or fee conventions.
- Have a different as-of time than the transaction under check.
- Be generated under a different rounding mode than the producer.
- Sit in a `PENDING` batch that has not passed completeness/control gates.

T33/T37/T38 illustrate **reference source errors**, without concluding the observed value is numerically wrong. When expected itself is invalid, route an incident to the reference owner while preserving both raw expected and observed pointers—never overwrite expected with observed to turn dashboards green.

### 17.2. Required Information in Decision/Evidence Records

| Field | Role |
|---|---|
| `source_event_id, revision, record_key` | Identity key and idempotent replay |
| `reference_id, reference_revision` | Actual expected source |
| `source_snapshot_id, reference_snapshot_id` | As-was-known reproducibility |
| `source_cutoff, reference_cutoff, finalized_at` | Finality verification |
| `expected_text, observed_text` or immutable secured pointers | Pre-normalization source values |
| `expected_currency, observed_currency, unit` | Prevents cross-unit comparison |
| `expected_decimal, observed_decimal` | Post-validation values (no lossy rounding) |
| `contract_scale, magnitude_limit, lexical_policy_version` | Parse/validity basis |
| `business_purpose, tolerance_policy_version` | Threshold basis |
| `signed_delta, abs_delta, tolerance_raw` | Numeric decision evidence |
| `disposition, reason_priority, evaluation_at` | Explainable outcome |
| `error_ledger_id, owner, incident_id` | Investigation and remediation |
| `publication_policy_decision` | Whether consumers may use the record |

Sensitive metadata must follow data-minimization and privacy policies. Never put raw payment identifiers on public dashboards; if stable correlation tokens are needed, use keyed/permissioned tokenization with audit logs.

### 17.3. Policy Changes Require Versioning and Restatement

Suppose `PREVIEW` tightens from `relative=0.001` to `0.0005`:
- T02 (`e=100, delta=0.10`) gets new threshold `max(0.01,0.05)=0.05` → flips from `WITHIN` to `FAIL`.
- T34 (`e=300, delta=0.30`) gets new threshold `0.15` → flips from `WITHIN` to `FAIL`.
- Older decisions must retain the old policy version for reproducibility; reporting under the new policy requires a **versioned re-evaluation**.
- Never overwrite history to pretend previous runs used the new threshold.
- For `SETTLEMENT` hard gates, users must never switch themselves to `PREVIEW` to legitimize discrepancies; exceptions require formal approval/risk workflows.

**Rule version** and **source reference version** are orthogonal axes. Two metrics are comparable only when both align.

## 18. Implementation Pipeline, Flow Diagram, and Error Handling

### 18.1. Decision Flow

~~~mermaid
flowchart TD
    A["Source candidate + reference pointer"] --> B{"Snapshot/manifest FINAL?"}
    B -->|No| X["EVIDENCE_NOT_FINAL / HOLD"]
    B -->|Yes| C{"Observed present?"}
    C -->|No| Y["MISSING_OBSERVED"]
    C -->|Yes| D{"Currency and purpose match policy?"}
    D -->|No| Z["CURRENCY_MISMATCH / UNSUPPORTED / UNKNOWN PURPOSE"]
    D -->|Yes| E["Parse expected decimal + scale/range"]
    E -->|Bad| R["REFERENCE_* / owner investigation"]
    E -->|Valid| F["Parse observed decimal + scale/range"]
    F -->|Bad| O["OBSERVED_* / source investigation"]
    F -->|Valid| G["Compute signed delta, abs delta, exact tolerance"]
    G --> H{"abs delta == 0?"}
    H -->|Yes| I["PASS_EXACT"]
    H -->|No| J{"abs delta <= tolerance?"}
    J -->|Yes| K["PASS_WITHIN_TOLERANCE"]
    J -->|No| L["FAIL_OUTSIDE_TOLERANCE"]
    I --> M["Metrics + evidence + publication policy"]
    K --> M
    L --> M
    R --> M
    O --> M
    X --> M
    Y --> M
    Z --> M
~~~

**There is no step** saying "if comparison fails, round the value to fit the threshold." Input errors, reference errors, and business-amount discrepancies follow separate handling paths.

### 18.2. Outputs with Distinct Responsibilities

- **Evaluation metrics:** counters/denominators by dataset/rule/window/purpose/currency, covering failed and non-comparable cases alike.
- **Durable evidence/error ledger:** source pointers, reasons, versions, secured raw references; audit completeness preserved even if diagnostic samplers saturate.
- **Bounded diagnostic samples:** a few redacted records for RCA with quotas, TTLs, and ACLs. Sample size must never substitute for full error counts.
- **Publication decision:** driven by raw DQ outcomes, finality, criticality, and consumer purpose; can `HOLD` even when `PREVIEW` is within tolerance.

### 18.3. States When the Evaluator Runs Out of Resources

On:
- JSON parser OOM;
- reference lookup timeout;
- numeric validator exception;
- database write failure;
- checkpoint/manifest mismatch;

the pipeline must emit **`ERROR_EVALUATING`/`UNKNOWN`** per contract rather than skipping the window and reporting 0 failures. A Java job using `BigDecimal` correctly is still a broken DQ system if it **drops events, double-counts replays, or misses source coverage**.

## 19. Java Performance and Data Scale

### 19.1. `BigDecimal` Has Overhead, Yet Cheaper Than Inaccuracy

Compared to primitive `double`, `BigDecimal` allocates objects and performs slower arbitrary-precision decimal arithmetic. Still, in monetary reconciliation requiring exact digits, tiny errors corrupt business state; never "optimize" by silently switching to `double`.

Valid optimizations:
1. Parse decimal text **once** at the trust boundary and pass canonical `BigDecimal` inside the pipeline.
2. Reuse `BigDecimal.ZERO` and static immutable policy constants rather than calling `new BigDecimal("0.01")` per record.
3. Avoid `toPlainString()` on every hot-path log call.
4. Skip computing `relative_error=divide(...)` unless dashboards need it; compare via multiplication.
5. Bound input length, precision/scale, and record size **before** parsing.
6. Stream/chunk sources instead of loading all records in memory.
7. Cache immutable policy snapshots with TTL/versioning, invalidating on revocation or version bump rather than looking up config per row.
8. Track allocation rates, GC pauses, p95 latency, source lag, and throughput.
9. If business data mandates integer minor units, `longValueExact()` works after checking magnitude/scale and guarding sums against overflow—noting not all valid demo USD amounts fit in signed `long` cents.
10. With JDBC, use `ResultSet.getBigDecimal` on SQL `NUMERIC`/`DECIMAL`; never read `getDouble` and convert back to `BigDecimal`.

### 19.2. Magnitude and Overflow

A `BigDecimal` can hold huge numbers; **that is no reason to accept 10-million-digit inputs**. Enforce lexical max lengths and application magnitude contracts to prevent CPU/memory exhaustion. When converting:
- `longValue()` silently drops fractional digits and overflows.
- `longValueExact()` enforces integer exactness and `long` bounds.
- Converting USD to cents: `amount.movePointRight(2).longValueExact()` works only within signed `long` cents.
- `T24=100000000000000000.00` USD equals \(10^{19}\) cents, **overflowing signed `long`** even though `BigDecimal` handles it accurately.
- Reference SQL `NUMERIC` can hold values larger than Java `long`; keep identical range contracts on both sides.

### 19.3. Avoiding Performance Regressions Under Strict Policies

At high event rates:
- Benchmark realistic scale/precision distributions, not just small numbers.
- Test long invalid strings, `NaN`, `Infinity`, exponents, Unicode, and skewed inputs.
- Test 0%, 1%, and 100% malformed amount rates.
- Monitor validation throughput, memory, retry pressure, and writer queues.
- Verify exact-number correctness on all 40 golden fixtures plus large-scale regressions.
- Never replace `UNNECESSARY` with `RoundingMode.HALF_UP` because it is "faster" and avoids throwing.
- Never stall the entire pipeline over a backed-up diagnostic sample writer if policy allows dropping **diagnostic samples only**; essential counters and evidence must stay durable.

## 20. Replay, Checkpointing, and Consistency with SQL Sources

### 20.1. Event Identity and Revisions

Incoming data can contain:
- identical `source_event_id` redelivered (network retry);
- a valid correction revision with a modified amount;
- the same invoice ID with multiple distinct line items;
- post-settlement adjustments in the reference ledger;
- business statuses `CHARGED`/`REFUNDED`/`REVERSED`.

Blindly summing all arrivals double-counts amounts. Use composite identities such as `source|partition|event_id|revision|business_line_id` and rules **selecting the authoritative revision**. Technical duplicates differ from an actual numeric mismatch post-reconciliation.

### 20.2. Data Contract Checkpoints

A reliable checkpoint tracks:
- source/partition offsets or snapshot high watermarks;
- source event/revision identity ledgers;
- rule version and tolerance policy version;
- currency/amount contract version;
- expected reference snapshot/cutoff and completeness manifest;
- exact/within/outside/non-comparable counters;
- error-ledger output transaction IDs and record-level idempotency;
- sample selection state if diagnostic reproducibility is required;
- last finalization time and publication gate status.

Committing source offsets **before** metrics risks losing errors on crash; committing metrics before offsets without idempotency risks double-counting. Coordinate transactions, outboxes, and checkpoints cleanly rather than claiming "Java runs `BigDecimal` so it's exactly once."

### 20.3. Handling Late Sources and Restatements

A delayed reference or new correction can move T16 from `EVIDENCE_NOT_FINAL` to a numeric disposition **in a new re-evaluation**. Never rewrite T16's history to pretend the result was known before cutoff. Store:
- when the system learned the data (processing/ingestion time);
- business effective time (event/effective time);
- evidence snapshot/version;
- assessment as-of and run ID;
- correction/restatement links.

Consumers may already have acted on the earlier decision; when re-evaluation changes outcomes, notify downstream per SLA/risk policy.

## 21. Common Pitfalls in Numeric Checks with Java/SQL

| Anti-pattern | Quality Defect or Risk | Mitigation |
|---|---|---|
| `new BigDecimal(0.1)` for money | Binary approximation stored | Construct from decimal text or integer minor units |
| Parsing JSON numbers as `double` then `BigDecimal` | Precision already lost | Preserve decimal representation |
| `a.equals(b)` for numeric equality | Differing scale causes false mismatch | `compareTo==0` |
| Uncanonicalized `HashSet<BigDecimal>` | `2.0` and `2.00` become distinct keys | `setScale` + business key contract |
| Estimating tolerance with `double` epsilon | Unstable boundaries | `BigDecimal` thresholds |
| Rounding `actual` before comparing | Legitimizes malformed input | `UNNECESSARY` scale check |
| Rounding tolerance down to 2 decimals | False rejects or false accepts | Compare exact unrounded tolerance |
| `MathContext` precision 2 on large money | Rounds integer digits too | No precision cap in `add`/`subtract` |
| `absDelta.divide(expected)` when `expected=0` | Division by zero | Absolute fallback, ratio N/A |
| Omitting `abs(expected)` for negatives | Negative tolerances | Use magnitude |
| Inconsistent `<=` vs. `<` | Off-by-boundary errors | Inclusive contract and golden tests |
| One company-wide tolerance for all purposes | Admits ledger discrepancies | Purpose-specific policies |
| Falling back from `SETTLEMENT` to `PREVIEW` | Bypasses hard gate | Fail-closed policy resolver |
| Matching numeric USD/EUR as equal | Unit mismatch | Currency check before compare |
| Parsing VND with USD scale 2 | Wrong policy | Currency-specific scale |
| Treating missing reference as zero | Corrupts amounts and denominators | `REFERENCE_MISSING`/`UNKNOWN` |
| Comparing and passing `PENDING` evidence | False confidence | Finality gate |
| Letting `"NaN"` or exponents cast silently | Breaks lexical contract | Strict regex before parsing |
| Calling `trim` before input checks | Masks whitespace errors | Explicit normalization stage/version |
| Blindly replacing commas/dots | Wrong locale/currency | Locale-aware source contract |
| Treating trailing zeros as always invalid | False invalid on `2.000` | `UNNECESSARY` exact normalization |
| Writing `1.009` as `1.01` and passing | Silent input corruption | `INVALID_SCALE` |
| Coercing huge amounts to `long` | Truncation/overflow | Magnitude guard / `longValueExact` |
| Reading `getDouble` from JDBC `NUMERIC` | Loses exact representation | `getBigDecimal` |
| Summing signed deltas to declare accuracy | Offsetting errors cancel out | Per-record `abs` delta |
| Reporting only accepted/compared, hiding unknowns | Inflates coverage | Report 16 `not-comparable` |
| Counting only sampled stored failures | Understates defects | Count all violations |
| Using wrong reference version | Fake accuracy | As-of snapshot/revision |
| Per-line rounding vs. total-level policy | Inconsistent amount deltas | Defined rounding stage |
| Changing `RoundingMode` without versioning | Rewrites historical decisions | Policy version / restatement |
| Widening tolerance to hide producer bugs | Lingering workaround | Incident / root-cause / remediation |
| Logging raw amounts/payment IDs everywhere | Privacy/security exposure | Safe pointers, redaction |
| Using `event_id` in metric labels | Cardinality explosion | Bounded labels |
| Caching revoked policies without invalidation | Stale acceptance | Policy ETag/version and fail-closed |
| Evaluator OOM drops rows and reports 0 errors | False PASS | `ERROR_EVALUATING` & coverage |
| Floating-point averages for money audits | Precision drift | Contracted `BigDecimal` sums |
| Summing totals across mixed currencies | Invalid cross-unit addition | Partition by currency |
| Self-approving rule exceptions for tiny diffs | Bypasses governance | Authorized risk approval |

## 22. Runbook for Investigating Numeric Discrepancies and Tolerances

### 22.1. Steps 1–5: Preserve Evidence Before Fixing

1. Record run/source IDs, timeframe, rule/tolerance policy version, and source owner.
2. Verify input/reference snapshots are `FINAL` at matching cutoff; non-FINAL → `EVIDENCE_NOT_FINAL`.
3. Pull original decimal text/units from the secure evidence store rather than formatted/rounded UIs.
4. Check source identity, event revision, duplicates/retries, `amount_type`, and business status.
5. Check lexical/scale/range, currency, and expected/ref validity; assign exact reason codes.

### 22.2. Steps 6–10: Determine Arithmetic vs. Semantic Cause

6. Parse decimals exactly with `BigDecimal` and verify with `compareTo`, never `double`.
7. Compute `signedDelta`, `absDelta`, and exact purpose tolerance; check inclusive boundaries.
8. If caused by rounding stages, verify `HALF_UP`/`HALF_EVEN`, per-line vs. per-total, and formula sources.
9. If caused by FX, verify rate source/as-of, currency pair, units, precision, and conversion order.
10. If numbers match yet records fail due to incomplete references, classify `UNKNOWN`/`REFERENCE_*`; never mutate raw observed inputs.

### 22.3. Steps 11–15: Remediate, Re-Reconcile, and Close

11. Log error ledger/incidents with owners and fixes: producer correction, ledger restatement, schema fix, or business policy update.
12. Review hard gates and publication/consumer impacts; if `SETTLEMENT` is outside tolerance, `HOLD`/`ESCALATE` per procedure.
13. Apply corrections with new revisions and lineage without overwriting raw inputs/history; re-reconcile against authoritative snapshots.
14. Run regression/golden tests under identical policy and source/reference snapshots, checking missing/pending errors and coverage metrics.
15. Notify downstream if bad results were published; close incidents only after verified corrections, audit sign-off, and stable monitoring.

### 22.4. Remediation Matrix by Reason

| Reason | Primary Owner | Action |
|---|---|---|
| `OBSERVED_INVALID_DECIMAL` | Producer / schema owner | Fix serialization / localization |
| `OBSERVED_INVALID_SCALE` | Producer / business calculation owner | Verify scale / rounding stage |
| `OBSERVED_OUT_OF_RANGE` | Source owner / platform | Inspect values, overflow / guards |
| `REFERENCE_INVALID_*` | Reference / ledger owner | Verify source-of-truth |
| `REFERENCE_MISSING` | Manifest / reference owner | Reconcile population / key coverage |
| `EVIDENCE_NOT_FINAL` | Pipeline / SRE | Finalize source snapshot / cutoff |
| `CURRENCY_MISMATCH` | Source + finance data owner | Unit / FX contract |
| `UNSUPPORTED_CURRENCY` | Policy governance | Author unit-specific policy; never fall back |
| `PURPOSE_UNKNOWN` | Risk / business owner | Define and approve purpose |
| `FAIL_OUTSIDE_TOLERANCE` | Data / business owner | Root cause, correction, hold policy |
| `PASS_WITHIN_TOLERANCE` | Governance / consumer owner | Tag acceptance scope / version |
| `PASS_EXACT` | Data product owner | Passes numeric value only; verify remaining dimensions |

## 23. Practice Exercises A–AD with Solutions

### Exercise A — Why Might `0.1 + 0.2` Not Equal `0.3`?

A Java program runs `double x = 0.1 + 0.2` and checks `x == 0.3`.

**Solution:** Binary floating point cannot represent many decimal fractions exactly; addition often yields `0.30000000000000004`. Parse monetary text into `BigDecimal("0.1")` and add `BigDecimal("0.2")` to get exact decimal `0.3`. Never substitute arbitrary `double` epsilons for approved numeric tolerances.

### Exercise B — `BigDecimal.valueOf` or `new BigDecimal(double)`?

Compare `new BigDecimal("0.1")`, `BigDecimal.valueOf(0.1)`, and `new BigDecimal(0.1)`.

**Solution:** The string constructor preserves exact `0.1`. `valueOf(0.1)` uses `double`'s string form, usually producing `0.1`. `new BigDecimal(0.1)` captures the exact binary approximation of `0.1`, which is much longer. If upstream already introduced `double` rounding errors before calling `valueOf`, the true value is lost; use decimal strings or reliable minor units.

### Exercise C — `equals` vs. `compareTo`

`a = new BigDecimal("2.0")` and `b = new BigDecimal("2.00")`.

**Solution:** `a.equals(b)` is **`false`** due to differing scale. `a.compareTo(b) == 0` is **`true`** because numeric values match. Use `compareTo` for numeric accuracy; checking lexical scale is a separate validity rule.

### Exercise D — String with Three Zero Decimals

T19 expected `2.00`, actual `2.000`.

**Solution:** `setScale(2, UNNECESSARY)` converts actual to `2.00` losslessly, giving **`PASS_EXACT`**. Do not reject solely for extra trailing zeros when policy permits them.

### Exercise E — String with Nonzero Third Decimal Digit

T12 expected `1.00`, observed `1.009`.

**Solution:** **`OBSERVED_INVALID_SCALE`** because converting to `1.01` or `1.00` alters the value. Never use `HALF_UP` to legitimize `1.009` before evaluating accuracy.

### Exercise F — `PREVIEW` Threshold at 100 USD

T02 expected `100.00`, observed `100.10`.

**Solution:** `d=0.10`; `max(0.01, 100×0.001) = 0.10`; inclusive comparison gives **`PASS_WITHIN_TOLERANCE`**. This is not `PASS_EXACT`.

### Exercise G — Exceeding Threshold by One Cent

T03 expected `100.00`, actual `100.11`.

**Solution:** `d=0.11 > 0.10` → **`FAIL_OUTSIDE_TOLERANCE`**. Never round delta down to `0.10` before comparing.

### Exercise H — Absolute and Relative Both Equal One Cent

T04 expected `10.00`, observed `10.01`.

**Solution:** `T_abs=0.01`, `T_rel = 10×0.001 = 0.01`; `T=0.01`. `d=0.01` → **`PASS_WITHIN_TOLERANCE`**.

### Exercise I — Expected Equals Zero

T06 expected `0.00`, observed `0.01`.

**Solution:** `T_rel=0`, `T_abs=0.01`, `T=0.01`; `d=0.01` → **`PASS_WITHIN_TOLERANCE`**. Relative error `d/|expected|` is undefined; report `NOT_APPLICABLE`, never divide by zero.

### Exercise J — Expected Zero and Over Threshold

T07 expected `0.00`, observed `0.02`.

**Solution:** `d=0.02 > T=0.01` → **`FAIL_OUTSIDE_TOLERANCE`**. Never mistake near-zero tolerance for "any difference allowed."

### Exercise K — Negative Reference and `abs`

T08 expected `−100.00`, actual `−100.10`.

**Solution:** `signedDelta=−0.10`, `absoluteDelta=0.10`. `T_rel = 0.001×|−100| = 0.10` → **`PASS_WITHIN_TOLERANCE`**. Omitting `abs(expected)` yields a nonsensical negative threshold.

### Exercise L — Negative Reference Near Boundary

T09 expected `−100.00`, observed `−99.89`.

**Solution:** `signedDelta=+0.11`; `d=0.11 > 0.10` → **`FAIL_OUTSIDE_TOLERANCE`**. Sign indicates direction without changing absolute-threshold math.

### Exercise M — Large Number and Relative Tolerance

T10 expected `1000.00`, actual `1001.00`.

**Solution:** `T_rel=1.00`, larger than `T_abs=0.01`; `d=1.00` gives **`PASS_WITHIN_TOLERANCE`** in simulated `PREVIEW`. Never carry this over to `SETTLEMENT`.

### Exercise N — One Cent Over at Large Scale

T11 expected `1000.00`, actual `1001.01`.

**Solution:** `T=1.00`, `d=1.01` → **`FAIL_OUTSIDE_TOLERANCE`**. Compare `BigDecimal` directly without computing rounded ratios.

### Exercise O — `PENDING` Despite Matching Strings

T16 expected `50.00`, observed `50.00`, yet `evidence=PENDING`.

**Solution:** **`EVIDENCE_NOT_FINAL`**; source reference is unverified at cutoff, never `PASS_EXACT`. Require manifest/reference finality and a new run/re-evaluation.

### Exercise P — `NULL` vs. Whitespace

T14 `observed=NULL`, T26 `observed=" "` (one space).

**Solution:** T14 **`MISSING_OBSERVED`**; T26 **`OBSERVED_INVALID_DECIMAL`**. Missing fields and malformed fields are distinct failure modes needing separate metrics.

### Exercise Q — Matching Numbers, Different Currencies

T15 expected `40.00 USD`, observed `40.00 EUR`.

**Solution:** **`CURRENCY_MISMATCH`** before numeric comparison. Never treat 40 as equal to 40 across currencies, and never auto-convert FX without policy and rates.

### Exercise R — Valid Currency Name Lacking Policy

T30 expected and actual both `2.00 VND`; sample policy covers USD only.

**Solution:** **`UNSUPPORTED_CURRENCY`**, not an invalid observed value. Define VND scale/tolerance with business authority under a new version; never fall back to USD.

### Exercise S — `SETTLEMENT` Purpose Has Zero Tolerance

T22 expected `100.00`, actual `100.01`, purpose `SETTLEMENT`.

**Solution:** `T=0`, `d=0.01` → **`FAIL_OUTSIDE_TOLERANCE`**. T02 with identical expected and a larger `d` passes `PREVIEW`; that is the scope/purpose difference.

### Exercise T — Large `BigDecimal` Still Subtracts One Cent Accurately

T24 expected `100000000000000000.00`, actual `100000000000000000.01`, `SETTLEMENT`.

**Solution:** exact `d=0.01`; `T=0` → **`FAIL_OUTSIDE_TOLERANCE`**. Never cast to `double` or `long` cents, which lose precision or overflow.

### Exercise U — Value at Exact Exclusive Limit

T25 expected `1000000000000000000.00`, limit \(|x|<10^{18}\).

**Solution:** Equals limit so **`REFERENCE_OUT_OF_RANGE`**, even though actual matches textually. Reference input violates the contract; no valid numeric comparison occurs.

### Exercise V — Reference Has Invalid Scale

T33 expected `0.001`, observed `0.00`.

**Solution:** **`REFERENCE_INVALID_SCALE`**. This is a reference data (or scale contract) issue, not proof observed accuracy failed. Fix root cause rather than rounding expected to `0.00` to PASS.

### Exercise W — Missing Reference

T37 `expected=NULL`, `observed=10.00`.

**Solution:** **`REFERENCE_MISSING`**; no expected value exists to compute `d`. If the reference is `PENDING`, apply finality policy before blaming missing sources.

### Exercise X — Decimal Comma and Scientific Notation

T20 observed `20,01`; T29 observed `2e0`.

**Solution:** Both are **`OBSERVED_INVALID_DECIMAL`** under plain ASCII-dot lexical policy, even though locale-aware parsers might read them. Supporting locales or exponents requires dedicated normalization, versioning, and audits.

### Exercise Y — Negative Zero

T18 expected `0.00`, observed `−0.00`.

**Solution:** Numerically equal in `BigDecimal` → **`PASS_EXACT`**. If a negative sign carries reversal/credit semantics, enforce a separate business-status rule rather than relying on numeric comparison.

### Exercise Z — `HALF_UP` vs. `HALF_EVEN`

Compute `new BigDecimal("2.005").setScale(2, mode)`.

**Solution:** `HALF_UP=2.01`, `HALF_EVEN=2.00`; `UNNECESSARY` throws `ArithmeticException`. No default mode suits every domain; define per stage and version.

### Exercise AA — Per-Line Rounding vs. Total Rounding

Two raw line-tax amounts are `0.005`; `HALF_UP` scale 2.

**Solution:** Per line: `0.01 + 0.01 = 0.02`; sum raw first (`0.010`) then round = `0.01`. The difference is a **rounding stage contract**, not a `BigDecimal` bug.

### Exercise AB — Two Boundaries at 300 USD

T34 expected `300.00`, observed `299.70`; T35 observed `299.69`.

**Solution:** `T=0.30`. T34 `d=0.30` → **`PASS_WITHIN_TOLERANCE`**; T35 `d=0.31` → **`FAIL_OUTSIDE_TOLERANCE`**. Observed being below expected does not change the comparison condition.

### Exercise AC — Reporting Coverage and Acceptance

40 candidates: 8 exact, 7 within, 9 outside, 16 not comparable.

**Solution:** `comparable = 8+7+9 = 24`, `accepted = 8+7 = 15`; coverage = `24/40 = 60%` and accepted/comparable = `15/24 = 62.5%`. Showing only 62.5% while hiding the 16 non-comparable cases misleads stakeholders.

### Exercise AD — Offsetting Discrepancies in Totals

Two invoices each expect `100`, actual `100.11` and `99.89`, both `PREVIEW`.

**Solution:** Signed deltas `+0.11` and `−0.11` sum to `0`, yet **both FAIL at record grain** since `d=0.11 > 0.10`. Aggregate sum matching never substitutes for per-record accuracy; enforce both gates and open incidents when tolerances breach.

## 24. Golden Tests G01–G50: Verifying Per-Record Outcomes and Denominators

### 24.1. 50-Condition Test Matrix

The matrix enforces that Java and PostgreSQL emit the **exact same status per case**. Checking only the `8/7/9/16` totals is insufficient, as swapping two reasons leaves totals unchanged.

| ID | Condition | Expected |
|---|---|---|
| G01 | T01: Identical `100.00` strings | `PASS_EXACT` |
| G02 | T02: `100.10` hits `0.10` threshold | `PASS_WITHIN_TOLERANCE` |
| G03 | T03: `100.11` exceeds threshold | `FAIL_OUTSIDE_TOLERANCE` |
| G04 | T04: `10.01` hits `0.01` threshold | `PASS_WITHIN_TOLERANCE` |
| G05 | T05: `9.98` off by `0.02` | `FAIL_OUTSIDE_TOLERANCE` |
| G06 | T06: Expected `0`, observed `0.01` | `PASS_WITHIN_TOLERANCE` |
| G07 | T07: Expected `0`, observed `0.02` | `FAIL_OUTSIDE_TOLERANCE` |
| G08 | T08: Negative ref, delta `0.10` | `PASS_WITHIN_TOLERANCE` |
| G09 | T09: Negative ref, delta `0.11` | `FAIL_OUTSIDE_TOLERANCE` |
| G10 | T10: `1,000 USD` off by `1.00` exact boundary | `PASS_WITHIN_TOLERANCE` |
| G11 | T11: `1,000 USD` off by `1.01` exceeds | `FAIL_OUTSIDE_TOLERANCE` |
| G12 | T12: Observed `1.009` invalid scale | `OBSERVED_INVALID_SCALE` |
| G13 | T13: Observed `NaN` invalid decimal | `OBSERVED_INVALID_DECIMAL` |
| G14 | T14: Observed `NULL` | `MISSING_OBSERVED` |
| G15 | T15: USD vs. EUR | `CURRENCY_MISMATCH` |
| G16 | T16: Evidence `PENDING` | `EVIDENCE_NOT_FINAL` |
| G17 | T17: Exact `10.00` | `PASS_EXACT` |
| G18 | T18: Negative zero | `PASS_EXACT` |
| G19 | T19: `2.000` trailing zeros | `PASS_EXACT` |
| G20 | T20: `20,01` decimal comma | `OBSERVED_INVALID_DECIMAL` |
| G21 | T21: `12.340` trailing zeros | `PASS_EXACT` |
| G22 | T22: `SETTLEMENT` off by `0.01` | `FAIL_OUTSIDE_TOLERANCE` |
| G23 | T23: `SETTLEMENT` exact match | `PASS_EXACT` |
| G24 | T24: Large `SETTLEMENT` off by `0.01` | `FAIL_OUTSIDE_TOLERANCE` |
| G25 | T25: Reference at exclusive limit | `REFERENCE_OUT_OF_RANGE` |
| G26 | T26: Observed single space | `OBSERVED_INVALID_DECIMAL` |
| G27 | T27: Observed with `+` sign | `PASS_EXACT` |
| G28 | T28: Observed leading zero | `OBSERVED_INVALID_DECIMAL` |
| G29 | T29: Observed scientific notation | `OBSERVED_INVALID_DECIMAL` |
| G30 | T30: VND without policy | `UNSUPPORTED_CURRENCY` |
| G31 | T31: Negative ref near 0, delta `0.10` | `FAIL_OUTSIDE_TOLERANCE` |
| G32 | T32: `4.0000000000` normalizes exact | `PASS_EXACT` |
| G33 | T33: Reference `0.001` invalid scale | `REFERENCE_INVALID_SCALE` |
| G34 | T34: `300.00` and `299.70` at boundary | `PASS_WITHIN_TOLERANCE` |
| G35 | T35: `300.00` and `299.69` past boundary | `FAIL_OUTSIDE_TOLERANCE` |
| G36 | T36: `100.00` and `99.90` at boundary | `PASS_WITHIN_TOLERANCE` |
| G37 | T37: Expected `NULL` | `REFERENCE_MISSING` |
| G38 | T38: Expected `abc` | `REFERENCE_INVALID_DECIMAL` |
| G39 | T39: Observed exceeds magnitude limit | `OBSERVED_OUT_OF_RANGE` |
| G40 | T40: Business purpose `UNKNOWN` | `PURPOSE_UNKNOWN` |
| G41 | Fixture row count | `40` |
| G42 | `PASS_EXACT` count | `8` |
| G43 | `PASS_WITHIN_TOLERANCE` count | `7` |
| G44 | `FAIL_OUTSIDE_TOLERANCE` count | `9` |
| G45 | Non-comparable count | `16` |
| G46 | Accepted count | `15` |
| G47 | Comparable count | `24` |
| G48 | Comparable coverage | `24/40 = 60%` |
| G49 | Accepted/comparable rate | `15/24 = 62.5%` |
| G50 | Java/SQL fixture parity | `40` identical source rows and per-ID statuses |

### 24.2. SQL Verifying Per-ID Expected Status

~~~sql
SELECT
    case_id,expected_status,actual_status
FROM dq_num_decisions
WHERE expected_status IS DISTINCT FROM actual_status
ORDER BY case_id;
~~~

Expect **0 rows**. If rows appear, investigate **raw text, lexical grammar, scale, currency, purpose, finality, and tolerance** before changing code; never alter golden expectations to match unverified output.

### 24.3. SQL Verifying Counts Without Comparing Invalid Numbers

~~~sql
WITH c AS (
 SELECT
   COUNT(*) AS total,
   COUNT(*) FILTER (
     WHERE actual_status='PASS_EXACT'
   ) AS exact_count,
   COUNT(*) FILTER (
     WHERE actual_status='PASS_WITHIN_TOLERANCE'
   ) AS within_count,
   COUNT(*) FILTER (
     WHERE actual_status='FAIL_OUTSIDE_TOLERANCE'
   ) AS outside_count,
   COUNT(*) FILTER (
     WHERE actual_status NOT IN (
       'PASS_EXACT','PASS_WITHIN_TOLERANCE',
       'FAIL_OUTSIDE_TOLERANCE'
     )
   ) AS not_comparable
 FROM dq_num_decisions
)
SELECT *,
  (total=40 AND exact_count=8 AND within_count=7
    AND outside_count=9 AND not_comparable=16)
      AS all_counts_correct
FROM c;
~~~

Expect `all_counts_correct=TRUE`. This is not an actual runtime execution log: learners must run it in a test database to verify runtime execution.

### 24.4. Additional Tests: Policy Strictness and Numeric Boundaries

| Negative / Boundary Case | Expected |
|---|---|
| Exact numeric `2.0` vs. `2.00` | `compareTo==0`, `equals==false` |
| `new BigDecimal(0.1)` vs. decimal `0.1` | Numerically unequal |
| `valueOf(0.1)` vs. decimal string `0.1` | Equal for `0.1` |
| `setScale(2,UNNECESSARY)` on `2.000` | No exception, returns `2.00` |
| `setScale(2,UNNECESSARY)` on `1.009` | Throws / `INVALID_SCALE` |
| `HALF_UP` on `2.005` | `2.01` |
| `HALF_EVEN` on `2.005` | `2.00` |
| `HALF_UP` on `−2.005` | `−2.01` |
| Two raw `0.005` lines rounded per line | `0.02` |
| Summed raw prior to rounding | `0.01` |
| `e=0, d=0.01` | Relative report `N/A`, absolute fallback |
| `e<0, d=0.10, e=−100` | Threshold `0.10` |
| Exact match at threshold | Inclusive acceptance |
| One cent above threshold | `FAIL` |
| `e=15.00, Trel=0.015` | Do not round to `0.02` before comparing |
| Large number `10^17 + 0.01` | Exact `BigDecimal` delta `0.01` |
| Magnitude equal to `10^18` | `OUT_OF_RANGE` |
| `PENDING` evidence with matching amounts | `EVIDENCE_NOT_FINAL` |
| Missing reference with valid observed | `REFERENCE_MISSING`, never numeric FAIL |
| Unsupported currency with matching numbers | `UNSUPPORTED_CURRENCY` |
| Unknown policy | Never falls back to `PREVIEW` |
| SQL numeric input cast to `numeric(20,2)` before validation | Must not miss invalid scale |
| Java DECIMAL parser accepting exponents by default | Must enforce strict lexical rule |
| `BigDecimal.divide` without rounding on `1/3` | May throw; diagnostic ratios must configure rounding |
| Stream replay of same event/revision | No double counting |
| Reference source changes snapshot | Versioned re-evaluation |
| Publication using `PREVIEW` status for settlement | Fail-closed policy |
| Parser timeout / monitor OOM | `ERROR_EVALUATING`, never PASS |

### 24.5. What the Golden Fixture **Does Not** Prove

- No real data source or ledger was read; all inputs are synthetic strings.
- Does not prove source manifest completeness, source-of-truth accuracy, or uniqueness.
- Does not validate real FX conversions or tax/fee policies.
- Provides no digital signatures, tenant permissions, or regulatory risk approvals.
- Neither the Java compiler, PostgreSQL SQL, nor STEP 6 academic Content QA ran during authoring of this lesson.
- Provides no latency, throughput, or RSS SLOs for production data.
- Never equates `PASS_WITHIN_TOLERANCE` with 100% quality score or publication `ALLOW`.

## 25. Checklist for Deploying a `BigDecimal` Numeric Check System

- [ ] Define dataset, record grain, source event ID/revision, and expected-key manifest.
- [ ] Identify authoritative reference/source-of-truth, snapshots, and `FINAL` cutoffs.
- [ ] Never use `double`/`float` for exact monetary reconciliation.
- [ ] Preserve JSON/CSV/DB inputs as decimal text or exact minor units until the parser.
- [ ] Enforce strict lexical checks, length caps, and byte/decompression limits.
- [ ] Separate `NULL`, empty, whitespace, `NaN`, `Infinity`, commas, and exponents.
- [ ] Version source locale normalization if applicable.
- [ ] Match currency/unit and business purpose before numeric comparison.
- [ ] Fail closed on unsupported currencies/purposes; never apply default tolerances.
- [ ] Validate raw expected/reference values separately from observed validity.
- [ ] Use `setScale(2, UNNECESSARY)` for scale-2 contracts to catch nonzero extra fractional digits.
- [ ] Never round invalid inputs to make them "valid."
- [ ] Enforce magnitude/precision limits and guard sums against `long` cents overflow.
- [ ] Use `compareTo` for numeric value equality so differing scales do not break comparisons.
- [ ] Remember `equals`/`hashCode` differ from `compareTo` when using `BigDecimal` as keys.
- [ ] Compute `signedDelta` and `absoluteDelta` using exact `BigDecimal`.
- [ ] Compute relative tolerances with `abs(expected)` to prevent negative thresholds.
- [ ] Handle `expected=0` cleanly without division by zero.
- [ ] Assign owners, units, and purposes for absolute/relative/combined/exact thresholds.
- [ ] Compare deltas against **unrounded** thresholds, inclusive/exclusive per contract.
- [ ] Keep `PREVIEW` and `SETTLEMENT` policies isolated; never swap implicitly.
- [ ] Specify `RoundingMode` at calculation stages with explicit versioning.
- [ ] Reconcile per-line vs. invoice-level rounding separately.
- [ ] Run lexical guards on text before casting to SQL `NUMERIC`.
- [ ] Never cast SQL inputs to fixed-scale prior to input scale validation.
- [ ] Align regex, range, scale, reason priority, and policy version across Java and SQL.
- [ ] Separate DQ source `FAIL` from evaluator `ERROR` and `PENDING` references.
- [ ] Never treat exact numeric equality in one dimension as passing all six dimensions.
- [ ] Display `exact=8`, `within=7`, `outside=9`, and `not-comparable=16` on dashboards.
- [ ] Report `coverage=24/40` and `acceptance=15/24` with clear denominators.
- [ ] Never put `eventId`, raw amounts, or PII in metric labels.
- [ ] Preserve all failures in the error ledger/evidence even when diagnostic samples are capped.
- [ ] Bound memory and enforce idempotency on writer queues, retries, and checkpoints.
- [ ] Trigger versioned re-evaluation/restatement on late source revisions.
- [ ] Never waive hard financial gates using `PREVIEW` tolerance.
- [ ] Privacy: store raw sensitive values in ACL-restricted stores; redact/TTL diagnostic samples.
- [ ] Include all 40 fixture IDs and all 50 golden checks G01–G50 in regression suites.
- [ ] Stress-test with invalid and extreme data, not happy paths alone.
- [ ] On monitor timeout, OOM, or missing reference, emit `UNKNOWN`/`HOLD`, never PASS.
- [ ] Assign owners/approvers and remediation runbooks for discrepancies.
- [ ] Claim "QA passed" only with execution evidence; STEP 6 academic review occurs separately.

## 26. Designing a Complete Production Control

### 26.1. What Fields Should an Accuracy Rule Contain?

Example rule metadata (schematic):

~~~yaml
rule_id: usd_amount_accuracy
version: dq-numeric-policy-v1
dimension: accuracy
dataset: payment_events
grain: source_event_id+revision
reference: finalized_ledger_snapshot
input_decimal_format: plain_ascii_decimal
currency: USD
amount_type: booked_amount
scale: 2
magnitude_absolute_exclusive: "1000000000000000000"
purposes:
  PREVIEW:
    absolute_tolerance: "0.01"
    relative_tolerance: "0.001"
    mode: MAX
  SETTLEMENT:
    absolute_tolerance: "0.00"
    relative_tolerance: "0"
    mode: EXACT
tolerance_boundary: INCLUSIVE
reference_finality_required: true
invalid_reference_behavior: ERROR_EVALUATING
publication_gate: depends_on_consumer_and_criticality
evidence:
  source_snapshot: required
  reference_snapshot: required
  rule_version: required
  raw_decimal_pointer: restricted
~~~

This is not lesson status/metadata YAML; it is an **illustrative content example** to help learners design rules. Using `"payment_events"` does not imply any organization deploys this exact policy.

### 26.2. Example Output That Explains Without Hiding Defects

~~~json
{
  "record_id": "T02",
  "source_snapshot": "synthetic-source-v1",
  "reference_snapshot": "synthetic-ledger-v1",
  "policy_version": "dq-numeric-policy-v1",
  "purpose": "PREVIEW",
  "currency": "USD",
  "reference_text": "100.00",
  "observed_text": "100.10",
  "expected_decimal": "100.00",
  "observed_decimal": "100.10",
  "signed_delta": "0.10",
  "absolute_delta": "0.10",
  "unrounded_tolerance": "0.10000",
  "status": "PASS_WITHIN_TOLERANCE",
  "numerically_equal": false,
  "publication_state": "REQUIRES_CONSUMER_POLICY"
}
~~~

A consumer must not blindly publish just by reading `status` when publication policies impose restrictions, source manifests are unfinalized, duplicate IDs exist, or business values were adjusted.

### 26.3. What Happens When Policy Changes?

When tightening the `PREVIEW` threshold:
- Create a **new policy version**.
- Record query/code hash, approving owner, effective time, and change reason.
- Rerun golden fixtures in both Java and SQL.
- Inspect flipped decisions (e.g., T02 and T34 under `relative=0.0005`).
- Preserve historical decisions, source snapshots, and publication/consumer usage records.
- Update dashboard/alert baselines if measurement targets changed.
- Never overwrite raw expected/observed values or prior as-of decisions.

### 26.4. Combining Multiple Quality Dimensions

Numerical accuracy is only one piece:
- **Completeness:** expected key coverage, missing actual/reference.
- **Validity:** decimal parsing, allowed scale/range, currency.
- **Accuracy:** exact match or delta vs. reference within tolerance.
- **Consistency:** amounts across ledger, invoice, payment state, and FX conventions.
- **Uniqueness:** no double-counting of events/revisions.
- **Timeliness:** reference cutoffs, late corrections, event vs. processing/availability lag.

Any composite score must weight by business use case, policy criticality, and `UNKNOWN` handling. Never treat a tolerance-accepted percentage as a blanket "green card" for the whole data product.

## 27. Summary

1. **`BigDecimal` preserves exact decimals** when constructed from valid decimal text; it cannot fix upstream binary-float precision loss or flawed references.
2. **Parsing, scale, currency, and finality are preconditions** for numeric accuracy. `NULL`, `NaN`, extra fractional digits, unsupported currencies, and `PENDING` are not outside-tolerance comparison failures.
3. **`equals` differs from `compareTo`**; canonicalize via `setScale(2, UNNECESSARY)` before comparing values, never rounding contract-violating inputs.
4. Tolerances require **purpose-aware policies**. The sample `PREVIEW` uses \(\max(0.01,0.001|expected|)\) and `SETTLEMENT` uses `T=0`; each choice carries distinct risk semantics.
5. **Compare tolerances unrounded** via `compareTo`, handle `expected=0` and negative references properly, and retain signed/absolute deltas for evidence.
6. **`RoundingMode` belongs to calculation stages.** `HALF_UP`/`HALF_EVEN` and per-line vs. total rounding produce different outcomes and require versioned contracts.
7. **Never mix units, currencies, FX, or as-of times:** equal numbers alone never prove valid business amounts.
8. The 40-case dataset yields **8 `PASS_EXACT`, 7 `PASS_WITHIN_TOLERANCE`, 9 `FAIL_OUTSIDE_TOLERANCE`, and 16 non-comparable**. Comparable coverage **60%** and acceptance among comparable **62.5%** must always appear together.
9. Java 17 and PostgreSQL `NUMERIC` demonstrate identical fixtures and reason priorities; real production requires live regression, checkpoints, audits, permissions, and source finality.
10. The **`DATA_QUALITY`** service aims for **complete, valid, accurate, consistent, unique, and timely** data. Sound numeric checks must be **mathematically exact and transparent about measurement conditions**, not just engineered to show green PASS counts.
