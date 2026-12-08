# Arithmetic Correctness Under Overflow, Rounding, and Precision Loss

A program adding two integers can return a negative number even though both inputs are positive. A billing application can end up off by one unit after repeated calculations and rounding. A seemingly simple condition, `0.1 + 0.2 == 0.3`, can evaluate to false in common floating-point arithmetic.

This is not necessarily a syntax error. The issue is that **mathematical arithmetic** and **operations executed on finite computer representations** are not always equivalent. An algorithm proven right on unbounded integers or exact reals may no longer hold intact when the program uses 32-bit integers, binary floating-point numbers, rounding rules, or overflowing operations.

Within the *Program Correctness* chapter of computer science fundamentals, this lesson connects pre/postcondition logic, data representation, algorithms, complexity, operating systems, networks, and databases. The goal is recognizing when numeric results are **trustworthy against specification**, designing calculations to reduce discrepancies, and testing cases that ordinary examples miss.

## 1. Three Layers to Distinguish When Saying a Result Is “Right”

Consider the requirement: “Compute total revenue of orders”. There are at least three layers:

1. **Mathematical model:** revenue is defined as the sum of which numbers? Is the unit VND or cents? Must canceled or refunded orders be excluded?
2. **Representation model:** are values stored as `int32`, `int64`, `float64`, exact decimals, or integers in minor currency units?
3. **Execution model:** can addition overflow? Round per line item or at period end? Do data from different services share the same unit and rounding method?

A program can be syntactically valid and use the right business formula yet still give wrong results because an intermediate value leaves the representable domain or two calculations round differently.

| Risk | Example | What specification must define |
| --- | --- | --- |
| **Overflow** | Product of quantity and unit price exceeds integer type | Input domain, result type, and out-of-range handling |
| **Rounding** | 0.5-cent tax rounded up or to even | Target precision, rounding rule, and application timing |
| **Loss of precision** | Adding a tiny number to a huge one, then subtracting | Acceptable error bound and evaluation method |
| **Loss on type conversion** | Converting a large integer to `float` | Input/output types, whether conversion is exact |
| **Order-dependent discrepancy** | Summing a million floats in a different order | Reproducibility requirement, numerical stability |

### Exact Rightness or Rightness Within Tolerance?

For array indices, user IDs, order counts, or monetary amounts specified in integer units, **absolute exactness** is usually needed: off by one unit is unacceptable.

For simulations, sensors, or real-number computations, results close to ideal values within a **published tolerance** can be acceptable. Then “right” does not mean every bit matches an exact mathematical real; it means **error lies within limits serving the problem**.

Never pick tolerances arbitrarily after seeing a program fail. A reliable contract defines **error targets and input domains before** selecting an algorithm.

## 2. Finite Integers and Overflow

An integer type using exactly \(w\) bits can represent only finitely many bit patterns. Two common interpretations:

| Representation | Value range with \(w\) bits | Example \(w=8\) |
| --- | --- | --- |
| **Unsigned** | \(0,\ldots,2^w-1\) | 0 to 255 |
| **Signed two's complement** | \(-2^{w-1},\ldots,2^{w-1}-1\) | −128 to 127 |

Suppose an 8-bit signed integer type defines addition as **wraparound modulo \(2^8\)**:

\[
120+10=130,\qquad130-256=-126.
\]

The machine result becomes **−126** under that wraparound model, even though the mathematical sum is 130. **Do not assume every language handles overflow by wrapping around**.

### Overflow Depends on Language and Operation

- **Java:** ordinary 32-bit `int` addition wraps in two's complement on overflow; `Math.addExact` throws `ArithmeticException` if the result is unrepresentable.
- **C/C++:** **unsigned** integer addition is defined modulo \(2^w\); yet **signed** integer overflow in ordinary arithmetic is **undefined behavior**, so wraparound must not be relied upon.
- **Python `int`:** has arbitrary precision within resource limits; `int` does not overflow at 32/64-bit boundaries like fixed types, though huge numbers consume memory and time.
- **JavaScript `Number`:** is generally 64-bit binary floating-point; integers are guaranteed exact representation only within the **safe integer** range from \(-(2^{53}-1)\) to \(2^{53}-1\). `BigInt` supports large integers under separate rules.

Java example:

```java
int max = Integer.MAX_VALUE;              // 2_147_483_647
int wrong = max + 1;                      // -2_147_483_648

try {
    int checked = Math.addExact(max, 1);  // Throws ArithmeticException
} catch (ArithmeticException e) {
    System.out.println("int overflow");
}
```

When working with large integers, **choosing data types, operations, and error-detection mechanisms** must follow the actual language, not merely math-book formulas.

### Intermediate Overflow Even When the Final Answer Is Small

Consider the average of two positive numbers:

\[
\text{average}=\frac{a+b}{2}.
\]

If `a` and `b` are both near the type's maximum, `a+b` can overflow **before** dividing by 2. The program is not protected by the fact that the true average fits in range.

In exact integer arithmetic, one can rewrite the expression as:

\[
a+\frac{b-a}{2}
\]

yet when using integer division, the **result rounding rule** must be defined; for negative integers or odd differences, it does not automatically preserve all rounding conventions of the original formula. Moreover, `b-a` can overflow if both numbers belong to an arbitrary signed range. Every overflow-avoiding transformation needs **proof on the concrete input domain**.

## 3. Checking for Overflow Before Performing Arithmetic

In an application where unit price and quantity are **non-negative** integers, we can state:

\[
0\le a,\quad 0\le b,\quad 0\le \text{result}\le MAX.
\]

Then a safe pre-addition check, for `a,b` already within type bounds, is:

\[
a+b\le MAX \iff a\le MAX-b.
\]

Instead of adding first and checking afterward, check `a <= MAX - b` **before adding**. For \(a,b\ge0\), `MAX-b` stays non-negative and in range.

Similarly, for multiplying two non-negative integers, if `b>0`:

\[
a\cdot b\le MAX\iff a\le \left\lfloor\frac{MAX}{b}\right\rfloor.
\]

If `b=0`, the product is 0 and causes no overflow on the stated domain.

### Python Code Illustrating 64-Bit Overflow Checking

Python `int` does not overflow at 64 bits, so this snippet simulates the contract for a 64-bit signed integer type:

```python
INT64_MAX = (1 << 63) - 1


def add_nonnegative_int64(a: int, b: int) -> int:
    if type(a) is not int or type(b) is not int:
        raise TypeError("Requires two integers")
    if not (0 <= a <= INT64_MAX and 0 <= b <= INT64_MAX):
        raise ValueError("Input outside non-negative int64 range")
    if a > INT64_MAX - b:
        raise OverflowError("Sum exceeds int64")
    return a + b


def multiply_nonnegative_int64(a: int, b: int) -> int:
    if type(a) is not int or type(b) is not int:
        raise TypeError("Requires two integers")
    if not (0 <= a <= INT64_MAX and 0 <= b <= INT64_MAX):
        raise ValueError("Input outside non-negative int64 range")
    if b != 0 and a > INT64_MAX // b:
        raise OverflowError("Product exceeds int64")
    return a * b
```

With **negative numbers**, one must also examine lower bound `MIN`, operand signs, and special cases. The example above deliberately restricts inputs to non-negative integers so check formulas stay simple and contract-compliant. In C/C++ or other fixed-width languages, prefer checked arithmetic libraries, wider types, or supported overflow-detection tools.

### Other Integer Pitfalls

- **Most negative value:** in \(w\)-bit signed representation, \(-2^{w-1}\) has magnitude \(2^{w-1}\), outside the positive range of the same type. Thus `abs(MIN)` may be unrepresentable in that type.
- **Cast before or after operation:** if `a` and `b` are 32-bit, computing `a*b` before casting to 64-bit can be too late; widen operands before multiplying, per language rules.
- **Integer division:** `7 // 2` and `7 / 2` in Python yield different result types; for negative numbers, floor division differs from truncation toward zero in some languages.
- **Large size computations:** indices, byte totals, `count*item_size`, and `offset+length` also risk overflow, causing memory access errors or flawed bounds checks.

These cases arise frequently in file handling, tables, buffers, and indexing algorithms, even when a program does no “advanced math”.

## 4. Index Design and Safe Bounds

Binary search is a classic example of a mathematically right formula that can fail in finite integer types.

Given two boundaries `left` and `right`:

```text
mid = (left + right) / 2
```

In mathematical integer arithmetic, this is the midpoint. Yet `left+right` can overflow numeric bounds even when both initial indices are valid.

With invariant `0 <= left <= right <= MAX`, we can use:

```text
mid = left + (right - left) / 2
```

with integer floor division under defined conventions. Because `right-left` is non-negative and no greater than `MAX`, this form avoids overflow in **adding two large indices** on the stated domain. It does not rescue other bugs such as an already invalid `right`, wrong boundary conditions, or unsafe type conversions.

### Also Check Multiplications Computing Sizes

If an application wants to allocate `rows*columns*bytes_per_element` bytes, ensure **every intermediate multiplication** fits the size type. Checking only the final size after overflow occurred does not suffice.

A sound mindset:

1. Check all dimensions are non-negative and within valid bounds.
2. Compute products with a sufficiently wide type or checked multiplication.
3. Check the result against memory/file limits and API rules.
4. Only then allocate, read, or write data.

This illustrates combining **precondition logic, integer representation, and data-structure safety**.

## 5. Floating-Point Numbers Are Not Infinite-Precision Reals

For real numbers, computers commonly use **binary floating-point**. A nonzero finite number can be viewed as:

\[
x=(-1)^s\cdot M\cdot2^e,
\]

where `s` is the sign, `M` is a finite-length significand, and `e` is the exponent. IEEE 754 formats also specify representations for zero, subnormal numbers, infinity, and NaN.

The **binary64** format, commonly called “double precision”, uses 64 storage bits: 1 sign bit, 11 exponent bits, and 52 fraction bits. Normal numbers have **53 effective bits of binary precision** thanks to the implicit leading bit.

Decimal digits preserved accurately are roughly 15–17 significant digits, depending on interpretation and conversion. That **does not** mean every 15-digit decimal is stored with absolute exactness.

### Why Is 0.1 Usually Not Represented Exactly in Binary?

Just as `1/3` has an infinite decimal expansion `0.3333...`, certain terminating decimals have **infinite binary expansions**. For instance, \(0.1=1/10\) has no finite exact representation in binary.

When fitting that value into binary64, the machine must store a nearest value per the rounding rule. Therefore:

```python
print(0.1 + 0.2)            # 0.30000000000000004
print(0.1 + 0.2 == 0.3)     # False
print(0.1 + 0.2 - 0.3)      # A very small positive error
```

This is a consequence of **finite representation and rounding**, not proof that arithmetic addition failed. The literal `0.1` in code is already a binary approximation of an exact decimal fraction.

### Special Cases of IEEE 754

| Value kind | Meaning and notes |
| --- | --- |
| **Normal number** | Finite significand with controlled relative precision over the normal range. |
| **Subnormal number** | Represents values very close to 0 with gradually decreasing relative precision. |
| **\(+\infty\), \(-\infty\)** | Can arise in IEEE 754 operations/overflows; how a language reports errors depends on API and runtime mode. |
| **NaN** (*Not a Number*) | Indicates invalid numeric outcome for certain operations; follows special comparison rules. |
| **\(+0\), \(-0\)** | Two bit patterns for zero with opposite signs; usually compare equal yet can affect certain operations and special outputs. |

In Python:

```python
import math

bad = float("nan")
print(bad == bad)        # False
print(math.isnan(bad))   # True

positive_inf = float("inf")
print(math.isfinite(positive_inf))  # False
```

Do not use `x == float("nan")` to detect NaN: even NaN compared to itself is false. Before storing measurements, ranking, or averaging, an API may need explicit policies for NaN and infinity.

**Language note:** Python raises `ZeroDivisionError` on `1.0 / 0.0` with the ordinary operator; do not infer that every IEEE 754 program returns infinity without exceptions.

## 6. Precision Also Depends on Value Magnitude

In floating-point representation, the **spacing between adjacent representable numbers** changes with magnitude. Larger numbers generally have larger absolute gaps between neighboring representable values.

In binary64, the gap between `1.0` and the next larger representable number is:

\[
2^{-52}\approx2.22\times10^{-16}.
\]

This quantity is commonly called **machine epsilon**. It is not a fixed absolute error for every operation and every magnitude.

### Adding One Unit to a Very Large Number

```python
large = 1e16
print(large + 1.0 == large)  # True in common binary64
print(large + 2.0 == large)  # False
```

Near \(10^{16}\), the spacing between representable binary64 numbers is 2. Hence \(10^{16}+1\) falls between two adjacent representable values and rounds back, causing addition to “lose” one unit.

The same can occur when aggregating visit counts, reading large timestamps at fine resolution, or adding small sensor readings into a large accumulator.

### Overflow and Underflow in Real Numbers

- **Floating-point overflow:** mathematical value exceeds finite format range, leading to infinity or error depending on context.
- **Underflow:** magnitude is too small for the normal range, becoming subnormal or rounding to 0.
- **Loss of significant digits:** the number stays finite yet fails to retain all details after operations.

These are three related yet distinct phenomena. Data still having type `float` **does not guarantee** operations kept needed precision.

## 7. Error Classification and Error Amplification

We can distinguish:

1. **Input / measurement error:** original values are already slightly imprecise, e.g., temperature sensor calibration offset.
2. **Representation error:** converting decimal or ideal real numbers into finite numeric types.
3. **Operation rounding error:** addition, multiplication, division, or roots produce unrepresentable results requiring rounding.
4. **Algorithmic error:** expression formulation amplifies or accumulates small errors.
5. **Model error:** the formula solving the problem misdescribes the phenomenon or business rule.

Adding more bits solves only **part** of these issues. If a tax model is wrong or a sensor has large bias, using `float128` (where supported) cannot fix business logic errors.

### Absolute and Relative Error

Given reference value \(x\) and computed value \(\hat x\):

\[
E_{\text{abs}}=|\hat x-x|.
\]

When \(x\ne0\), relative error is:

\[
E_{\text{rel}}=\frac{|\hat x-x|}{|x|}.
\]

For example, with true value 1000 and computed value 999.99:

\[
E_{\text{abs}}=0.01,\qquad E_{\text{rel}}=10^{-5}.
\]

The same absolute error 0.01 would be huge if the true value were 0.001. When \(x=0\), relative error above is undefined; use absolute error or another suitable criterion.

### Operation Error and Problem Sensitivity

An **ill-conditioned** problem amplifies small input changes into large output changes. Meanwhile, an algorithm can be **numerically unstable** even when the problem itself is not overly sensitive, because its steps lose significant digits.

Two concepts to distinguish:

- **Conditioning:** sensitivity of the mathematical solution to small input perturbations.
- **Numerical stability:** how well an algorithm controls error when computing with finite numbers.

More bits alone cannot fix every data-sensitive problem; sometimes we must change modeling, scaling, algorithms, or precision requirements.

## 8. Loss of Significant Digits When Subtracting Nearly Equal Numbers

**Catastrophic cancellation** occurs when subtracting two nearly equal values wipes out many leading significant digits, making pre-existing operand errors large relative to the small sought difference.

Consider:

\[
f(x)=\sqrt{x^2+1}-x,\qquad x>0.
\]

For large \(x\), \(\sqrt{x^2+1}\) is very close to \(x\). Computed directly in binary64, both numbers can round to the exact same value so subtraction returns **0**, even though the mathematical answer is positive.

We can multiply numerator and denominator by the conjugate:

\[
\begin{aligned}
f(x)&=\frac{(\sqrt{x^2+1}-x)(\sqrt{x^2+1}+x)}
{\sqrt{x^2+1}+x}\\
&=\boxed{\frac{1}{\sqrt{x^2+1}+x}}.
\end{aligned}
\]

The two expressions are **mathematically equivalent** for \(x>0\), yet can differ dramatically in numerical stability when implemented.

```python
import math

x = 1e8
direct = math.sqrt(x * x + 1.0) - x
stable = 1.0 / (math.hypot(x, 1.0) + x)

print(direct)   # May equal 0.0
print(stable)   # Approximately 5e-9
```

`math.hypot(x, 1.0)` computes the corresponding length in a way that reduces overflow/underflow risk when summing squares. The conjugate rewrite avoids **subtracting two nearly equal numbers**. For other input domains, overflow, extrema, and specific assumptions must still be checked before claiming a formula is universally more stable.

### A Common Mistake

Replacing a formula with one that looks “cleaner” does not necessarily make the program more accurate. **Algebraic transformations preserve exact real values**, yet do not automatically preserve error propagation on finite representations.

When the expected result is much smaller than intermediate numbers, check for **subtracting nearly equal values** or rounding away details before continuing operations.

## 9. Rounding Must Have Clear Rules and Timing

When a number has more digits than target precision, we must **round** or truncate information. Common rules:

| Rule | Idea | Examples |
| --- | --- | --- |
| **Truncate toward zero** | Drop fractional part toward 0 | 2.9 → 2; −2.9 → −2 |
| **Floor** | Greatest integer not exceeding original | 2.9 → 2; −2.1 → −3 |
| **Ceiling** | Smallest integer not less than original | 2.1 → 3; −2.9 → −2 |
| **Half to even** | At exact midpoint, pick level with even last kept digit | 2.5 → 2; 3.5 → 4 when rounding to integer |
| **Half away from zero** | At exact midpoint, pick level with larger magnitude | 2.5 → 3; −2.5 → −3 |
| **Half toward \(+\infty\)** | At exact midpoint, pick algebraically larger level | 2.5 → 3; −2.5 → −2 |

Mode names can vary across languages, libraries, and business standards. For example, “ROUND_HALF_UP” in Python's `decimal` module rounds exact halfway values **away from 0** per the library's rule; do not infer negative-number behavior from the English word “up”.

### Why “.5 Rounds Up” Is Insufficient

For negative numbers, “up” can mean **toward positive infinity** or **away from 0**. The two give different answers for −2.5. Moreover, data stored in binary64 may **not equal the exact decimal printed on screen**, so it may not truly sit at the midpoint.

```python
print(round(2.5))       # 2 in Python: half to even
print(round(3.5))       # 4
print(round(2.675, 2))  # Often 2.67 due to binary representation
```

Do not assume every system rounds like Python. Financial APIs, analytics systems, and SQL engines can use their own rules.

### Early Rounding vs. Late Rounding Can Differ

Suppose three exact taxes each equal **0.005 units in a hypothetical currency targeting two decimal places**, and we use **half-up** rounding to 0.01:

- **Round per line:** 0.005 → 0.01; three lines total 0.03.
- **Sum first then round:** 0.005 × 3 = 0.015; rounded once becomes 0.02.

Two different results despite the exact same rounding rule. This example illustrates the difference in **rounding timing**, not a tax or accounting law for a specific country.

Therefore, a computation contract must state clearly:

1. **Units and number of decimal places kept**.
2. **Rounding mode** at exact midpoints.
3. **Which step rounds**: per item, per group, or final total.
4. **Handling negative numbers**, refunds, adjustments.
5. **Reconciliation requirements**: must the sum of rounded lines equal the rounded grand total?

## 10. Money Calculations: Minor-Unit Integers or Decimals?

Currency is a prime example needing **exactness per business rules**, where ambiguous binary-representation drift is unacceptable.

### Approach A — Integers in Minor Currency Units

When business rules fix values to two decimal places, store **integers of 1/100 units** instead of floats. E.g., 12.34 currency units are stored as 1234 “minor units”.

```python
def total_minor_units(unit_price_minor: int, quantity: int) -> int:
    if unit_price_minor < 0 or quantity < 0:
        raise ValueError("Price and quantity must not be negative")
    return unit_price_minor * quantity


print(total_minor_units(1234, 3))  # 3702 minor units = 37.02 major units
```

Pros: addition/subtraction and equality checks on integers are **exact** assuming no overflow and uniform units. Cons: division, tax percentages, or exchange rates can create **fractions smaller than the stored unit**, still requiring rounding rules. Also, decimal places vary by currency and product contract; never assume all currencies have two decimal places.

### Approach B — Decimals with Defined Semantics

Python's `Decimal` class represents base-10 numbers, fitting when exact input values like `"0.1"` and controlled rounding are needed:

```python
from decimal import Decimal, ROUND_HALF_UP, ROUND_HALF_EVEN

cent = Decimal("0.01")

value = Decimal("2.665")
print(value.quantize(cent, rounding=ROUND_HALF_UP))   # 2.67
print(value.quantize(cent, rounding=ROUND_HALF_EVEN)) # 2.66

amount = Decimal("0.1") + Decimal("0.2")
print(amount == Decimal("0.3"))  # True
```

**Construct `Decimal` from decimal strings or decimal-semantic sources**, not from `float` while assuming prior binary loss was recovered:

```python
print(Decimal("0.1"))  # Exact 0.1 in decimal representation
print(Decimal(0.1))    # Carries the binary64 approximation of 0.1
```

`Decimal` also obeys **precision context and rounding rules** of its operations; it does not turn every division into an exact terminating decimal. For example, \(1/3\) still needs finite precision to represent in decimal.

### Approach C — Exact Fractions Where Appropriate

For exact ratios or rational coefficients, use numerator/denominator pairs or `Fraction` to preserve exact values:

```python
from fractions import Fraction

ratio = Fraction(1, 3)
value = ratio * 6
print(value)  # 2
```

Yet numerators and denominators can grow huge and operation cost is not constant; when rendering to UI or converting to currency units, rounding rules are still needed.

**Design principle:** no single numeric type is universally optimal. Minor-unit integers are right and simple for fixed units; `Decimal` supports clear base-10 semantics and rounding; `Fraction` suits exact rational math; `float` fits many scientific and statistical calculations with tolerances.

## 11. Accumulated Error When Summing Many Floats

A single float addition can round. When summing **very many** values, rounding error can accumulate or amplify depending on summation order.

Consider three values:

\[
10^{16},\quad1,\quad-10^{16}.
\]

Exact mathematical sum is **1**. Yet summing left to right in binary64 can yield:

\[
\operatorname{fl}(10^{16}+1)=10^{16},
\]

then:

\[
\operatorname{fl}(10^{16}-10^{16})=0.
\]

Result becomes **0**, not 1.

```python
import math

values = [1e16, 1.0, -1e16]
print(sum(values))        # 0.0 in common binary64
print(math.fsum(values))  # 1.0
```

`math.fsum` uses a higher-precision summation method than ordinary sequential addition; it typically gives results much closer to the mathematical sum. Yet do not mistake it for **arbitrary-precision arithmetic** across all data types and range limits.

### Ways to Reduce Error During Aggregation

- **Compensated summation:** methods like Kahan or Neumaier maintain an auxiliary variable compensating for small lost rounding terms.
- **Pairwise summation:** shortens scale-mismatched addition chains, often giving better accuracy.
- **Sorting or grouping by magnitude:** sometimes reduces loss, though effect depends on data, signs, and algorithm; no single simple order is always optimal.
- **Using suitable numeric types:** exact summation with integers or sufficiently precise decimals if business rules demand it.
- **Monitoring data scale:** item count, extreme values, and bits required for the total.

### Never Assume Floating-Point Addition Is Associative

In real arithmetic:

\[
(a+b)+c=a+(b+c).
\]

Yet with machine floats:

\[
\operatorname{fl}(\operatorname{fl}(a+b)+c)
\]

does not necessarily equal:

\[
\operatorname{fl}(a+\operatorname{fl}(b+c)).
\]

This affects **parallel aggregation**, where addition order can shift with data partitioning or task completion timing. Two runs can differ in the last few bits even on identical inputs. If an application demands **bit-exact reproducibility**, specify grouping order, algorithm, and execution environment explicitly.

## 12. Comparing Reals with Tolerance Instead of Exact Equality

For binary floats, `x == y` may be unsuitable when `x` and `y` were computed via different operation sequences. Even so, **not every comparison should be replaced with a tolerance**.

For example, checking a computed value near `0.3`:

```python
import math

x = 0.1 + 0.2
print(x == 0.3)                 # False
print(math.isclose(x, 0.3))     # True under Python's default tolerances
```

A common criterion uses both relative and absolute tolerances:

\[
|a-b|\le\max\left(
\mathrm{relTol}\cdot\max(|a|,|b|),\,
\mathrm{absTol}
\right).
\]

In Python, `math.isclose(a, b, rel_tol=..., abs_tol=...)` uses this form for finite numbers, with separate rules for infinity and NaN.

### Why Are Both Tolerances Needed?

- **Relative tolerance** fits when allowed error scales with result magnitude.
- **Absolute tolerance** matters when results are near 0, because relative error at 0 is undefined.

For instance, if a sensor's specified accuracy is roughly ±0.01 measurement units, we might need `abs_tol=0.01` for a corresponding check, after clarifying what bound and confidence level that represents. Never copy `1e-9` or an arbitrary constant into every domain.

### When Is Exact Equality Necessary?

For:

- element counts;
- identifiers;
- integer-stored minor-unit money;
- Boolean values;
- discrete states per specification,

exact equality is generally **right and necessary**. Using tolerance for indices or integer balances could accept results **off by one unit**.

### Tolerance Does Not Fix Algorithmic Bugs

If the right answer is 100 yet the program returns 90, raising `abs_tol` to 10 only makes the test pass without fixing the bug. Tolerances must reflect **sensitivity, input error, specifications, and usage goals**, not convenience for getting tests green.

## 13. Algebraic Transformations and Algorithm Stability

In mathematics, two equivalent formulas give the exact same answer. When computed on machines, they can differ in **sensitivity to intermediate errors**.

### Example: Roots of a Quadratic Equation

For:

\[
ax^2+bx+c=0,\qquad a\ne0,
\]

discriminant:

\[
D=b^2-4ac.
\]

When \(D\ge0\), the usual real-root formula:

\[
x_{1,2}=\frac{-b\pm\sqrt D}{2a}.
\]

If `b` has huge magnitude, one numerator `-b ± sqrt(D)` can be the **difference of two nearly equal numbers**, losing significant digits. A more stable implementation across many cases uses:

\[
q=-\frac12\left(b+\operatorname{sign}(b)\sqrt D\right),
\]

with `sign(b)` chosen as 1 when `b>=0` and −1 when `b<0`. Then:

\[
x_1=\frac qa,\qquad x_2=\frac cq,
\]

when `q != 0`. Computing `x_2=c/q` uses the product of roots equaling `c/a` by Vieta's formulas.

This formula aims to avoid subtracting two nearly equal numbers in one branch. Yet it still requires handling **negative discriminant, \(c=0\), \(q=0\), overflow risk in \(b^2\) or \(4ac\)**, and extreme cases. A “stable formula” **does not mean** it is a complete robust solver for every input.

### When Should the Solution Method Change?

Design directions include:

1. **Algebraic rewriting** to avoid subtracting nearly equal numbers.
2. **Scaling** when intermediate values grow too large or too small.
3. **Reordering operations** or using more accurate summation.
4. **Switching numeric types** to integers, decimals, or higher precision where required.
5. **Accepting approximate results within tolerance**, with clearly defined check criteria.

Algorithm changes must rest on **analyzing likely errors**, not assuming more operations yield higher accuracy.

## 14. Arithmetic Errors Across Databases, Networks, and Operating Systems

A function's arithmetic correctness can break when data crosses **type and protocol boundaries**.

### 14.1. Databases: Numeric Types and Aggregation

A DBMS typically offers types such as:

- fixed-width integers;
- exact decimals with declared **precision/scale**;
- approximate floating-point types;
- date/time and interval types.

For example, `DECIMAL(12,2)` usually means up to 12 total decimal digits with 2 after the decimal point, yet **rounding rules, overflow checks, and error behavior** depend on the specific DBMS and configuration.

When aggregating with `SUM`, check the **aggregate's result type**, not only per-row types. A million rows with small quantities can still exceed the input type's capacity. If a price column uses an approximate type, `SUM` suffers floating-point error; if using exact decimals, check how precision/scale expands on aggregation.

**Do not assume** `SUM(price)` in the database has the exact same type and rounding rules as summing prices in application code. Reconciliation requires aligning units, formats, rounding stage, and target types.

### 14.2. APIs and JSON Serialization

Suppose a service sends a 64-bit integer transaction ID in JSON:

```json
{
  "transaction_id": 9007199254740993,
  "amount_minor": 1250
}
```

Value `9007199254740993` **exceeds the largest safe integer** of JavaScript `Number`, which is `9007199254740991`. If a JS client parses it as `Number`, it can round to **9007199254740992**, corrupting the transaction ID.

To preserve large identifiers across platforms, an API contract can transmit IDs as **decimal strings** and validate/parse them into appropriate integer types at the receiver:

```json
{
  "transaction_id": "9007199254740993",
  "amount_minor": 1250
}
```

This is a protocol design choice, not a rule that all large JSON numbers must be strings. What matters is that **both sender and receiver commit to the same semantics and value domain**.

### 14.3. Time and Timestamps

A large timestamp stored as a float with a tiny increment added can lose the increment because **float resolution coarsens at large magnitudes**. When microsecond or nanosecond precision is needed, systems may use:

- integer counts of time units from a clear epoch;
- pairs of seconds and fractional parts;
- dedicated time types defined in libraries.

Yet nanosecond integer counters also have bounded time spans and can overflow; define **epoch, units, range, and conversions** explicitly.

### 14.4. Execution Order and Reproducibility

OS scheduling and parallel environments can finish tasks in varying orders. If each task contributes a float to a sum, **aggregation order** can alter the last bits of the sum.

Environments may also use different rounding modes, fused multiply-add (FMA), or math libraries. If bit-exact reproducibility is required (e.g., simulation matching, calculation audits), specify:

1. Numeric types and formats.
2. Operation grouping order.
3. Rounding mode.
4. Library version/environment and optimizations that can alter arithmetic.

Not every program needs this level of control. For statistical analyses permitting tolerance, **tolerance-based equivalence checks** may be more appropriate than bit-for-bit matching.

## 15. Specifying and Testing Arithmetic Correctness

A good specification states not only mathematical formulas, but also **representation domains and error contracts**.

### Contract Example: Summing Money in Integer Units

Suppose we need the sum of \(n\) amounts `amounts`, each a non-negative integer, with result fitting in signed 64-bit integer:

**Precondition:**

\[
\forall a_i\in amounts:\quad 0\le a_i\le 2^{63}-1.
\]

**Postcondition on success branch:**

\[
\text{result}=\sum_{i=1}^{n}a_i,\qquad
0\le\text{result}\le2^{63}-1.
\]

**Failure branch:** if the mathematical sum exceeds the upper bound, return an overflow error **before storing a wrong value**. Do not mutate input.

```python
INT64_MAX = (1 << 63) - 1


def sum_nonnegative_int64(amounts: list[int]) -> int:
    total = 0
    for amount in amounts:
        if type(amount) is not int or not (0 <= amount <= INT64_MAX):
            raise ValueError("Invalid amount")
        if total > INT64_MAX - amount:
            raise OverflowError("Sum exceeds int64")
        total += amount
    return total


print(sum_nonnegative_int64([]))              # 0
print(sum_nonnegative_int64([100, 200, 300])) # 600
```

**Loop invariant:** after processing \(k\) amounts, `total` equals the mathematical sum of the first \(k\) amounts and remains within \([0,INT64\_MAX]\). Each iteration checks addition before mutating state, maintaining the property.

If the database must be **updated after each item** instead of only returning an in-memory value, the contract must also govern mid-execution error side effects. For example, an “all or nothing” requirement demands transaction mechanisms.

### Test Matrix for Arithmetic Bug Classes

| Group | Test data | Expectation |
| --- | --- | --- |
| Integer bounds | `MAX`, `MAX+1`, `MIN`, `MIN-1` if representable at input | No silent conversion or wraparound |
| Intermediate add/mul | Two numbers near `MAX` | Catch overflow **before** operation |
| Empty and zero | Empty array, divide by 0, multiply by 0 | Clear base/error rules |
| Negatives | Negative values, `MIN`, rounding negative values | Do not extrapolate positive-number rules |
| Floating-point | `0.1+0.2`, `1e16+1` | Avoid wrong comparison/type |
| Cancellation | `sqrt(x²+1)-x` with large `x` | Detect excessive error |
| Accumulation | `[1e16,1,-1e16]` | Check against stable sum or reference |
| NaN / infinity | Non-finite values | Reject or follow defined handling policy |
| Rounding ties | `2.665` rounded to two places | Right mode and timing |
| Protocol | Integers larger than \(2^{53}-1\) passing through JS | Identifier remains unaltered |

### Testing Against Reference Solutions

When testing numerical algorithms, one can use:

- **Arbitrary-precision integers** to compute exact references before fitting into 32/64-bit types.
- **`Decimal` or `Fraction`** from exact inputs for cases where binary floats diverge.
- **Property-based tests**: e.g., a checked add function must return the mathematical sum when in range, and raise an error when out of range.
- **Shrunk counterexamples**: when a large dataset fails, shrink to a few values exposing the cause like `MAX+1` or `[1e16,1,-1e16]`.

When using references, also check **independence and trustworthiness of the oracle**. If the reference uses the exact same data-type bug as tested code, both may agree on a wrong result.

### Arithmetic Verification and Machine Conditions

The familiar Hoare triple:

\[
\{P\}\ C\ \{Q\}
\]

has meaning when \(P\) and \(Q\) are interpreted under the **actual execution model**. For instance, proving non-negative integer sums increase monotonically holds only when addition neither wraps nor overflows negatively in the domain.

In languages with undefined signed overflow, proofs relying on “after overflow it becomes negative” are invalid. In floating-point types, algebraic identities like \( (a+b)+c=a+(b+c) \) cannot be used as machine identities to reorder calculations if correctness demands bit-exact results.

**Machine conditions must enter correctness proofs**, not only performance optimization.

## 16. Misconceptions That Commonly Cause Bugs

### Misconception 1: “If inputs fit the numeric type, the result will be safe”

False. Two values inside `int32` can yield a sum or product outside `int32`. Check **all intermediate and output values**, including index expressions, byte sizes, and group totals.

### Misconception 2: “Integer overflow always wraps around”

False across languages. Java `int` wraps, C/C++ unsigned integers use modulo, yet ordinary C/C++ signed overflow is undefined behavior. Python `int` lacks fixed 32/64-bit limits.

### Misconception 3: “`double` has ~15 digits, so 0.1 is stored accurately”

Not every short decimal is a finite binary fraction. `0.1` has no exact binary64 representation; significant digits measure a **precision limit**, not preservation of all decimal fractions.

### Misconception 4: “Rounding right at each step makes the total automatically right”

If business rules require **rounding after summing**, per-line rounding can give a different total. Conversely, if per-line rounding is required, rounding only the total can be wrong. You cannot choose rounding timing arbitrarily by coding preference.

### Misconception 5: “Using `math.isclose` for every equality check is safe”

Wrong for item quantities, identifiers, indices, or integer money. Too loose a tolerance can pass errors that must be rejected. Use approximate comparison only when **output is genuinely approximate** and error criteria exist.

### Misconception 6: “NaN is a number like any other”

NaN has special comparison semantics: it does not equal itself. Specify whether NaN and infinity are accepted, skipped, propagated, or rejected. Do not assume sorting, boundary comparisons, and averaging behave normally.

### Misconception 7: “Two algebraically equivalent formulas always give the same machine result”

Not when intermediate steps round. Addition order, subtracting nearly equal values, overflowing multiplications, and casts can alter results. **Mathematical equivalence** differs from **finite execution equivalence**.

### Misconception 8: “If app results are right, sending over the network keeps them right”

An exact `int64` can become an unsafe `Number` in a JavaScript app. A decimal value can convert to an approximate binary float, or currency units may be misinterpreted. Arithmetic correctness must hold **across all data boundaries**.

## 17. Self-Practice Exercises

Before checking answers, write down **data types**, **value domains**, **rounding rules**, and whether the operation is exact or approximate.

**Exercise 1 — Integer overflow.** An 8-bit signed two's-complement integer type defines addition as wraparound modulo \(2^8\). Compute the machine result of `120 + 10` and compare with the mathematical sum.

**Exercise 2 — Pre-multiplication overflow check.** With non-negative integers up to \(2^{63}-1\), state the condition checked before computing `a*b`. Why must `b=0` be handled separately?

**Exercise 3 — Intermediate overflow.** A function computes the average of two integers near the max value via `(a+b)//2`. Why can the result be wrong even though the mathematical average fits in range?

**Exercise 4 — Decimal representation.** Explain why `0.1 + 0.2 == 0.3` can be false in binary64. Name a suitable data type choice if exact decimal addition is needed for inputs like `"0.1"` and `"0.2"`.

**Exercise 5 — Rule-based rounding.** For exact decimal `2.665`, what results does rounding to two decimal places give under `half-up` and `half-even`?

**Exercise 6 — Rounding timing.** Three items equal exactly `0.005` units, rounded to `0.01` via `half-up`. Compute total when rounding per item then summing, vs. summing first then rounding once.

**Exercise 7 — Precision loss in summation.** Why can sequentially summing `[1e16, 1.0, -1e16]` in binary64 return 0 even though the mathematical sum is 1? Suggest an improvement.

**Exercise 8 — Cancellation.** With \(x=10^8\), explain why `sqrt(x*x+1)-x` can inaccurately return near 0. Write a mathematically equivalent formula avoiding near-equal subtraction.

**Exercise 9 — Tolerance near 0.** When expected value is 0, what fails with relative-error checking `abs(error)/abs(expected)`? Which tolerance should be used?

**Exercise 10 — Identifiers over network.** A `transaction_id` carries `9007199254740993`. Explain why a client using JavaScript `Number` may fail to preserve it and state an API formatting fix.

**Exercise 11 — Result data type.** Data has one million records, each valued 10,000,000. Compute the mathematical sum. Does a 32-bit signed integer suffice? What should be checked if using a database?

**Exercise 12 — Proving an invariant in checked addition.** For `sum_nonnegative_int64`, state an invariant and explain why `total > INT64_MAX - amount` must run before `total += amount`.

**Exercise 13 — Discrepancies in parallel execution.** Why can a parallel float summation differ in the last few bits across runs? When is “bit-exact match” more reasonable than tolerance checks?

**Exercise 14 — Exceptional inputs.** A real-array averaging algorithm receives `NaN`, `+Infinity`, and an empty array. Propose three handling rules to put in the specification rather than letting the language decide implicitly.

### Answers and Reference Hints

**Exercise 1.** Signed 8-bit domain is \([-128,127]\). Mathematical sum `120+10=130` exceeds upper bound; under the given wraparound rule, `130-256=-126`. Machine result is **−126**, not 130.

**Exercise 2.** For `b>0`, multiply only when `a <= INT64_MAX // b`. If `b=0`, product is 0, and `INT64_MAX // b` must not be computed due to division by 0.

**Exercise 3.** Addition `a+b` can overflow **before** dividing by 2. Need sufficiently wide types/operations, a rewritten formula proven on the input domain, or a language-provided safe midpoint function.

**Exercise 4.** Decimal fractions 0.1 and 0.2 have no finite exact binary representations, so inputs and intermediate values are rounded. `Decimal("0.1") + Decimal("0.2")` preserves exact decimal addition for these values.

**Exercise 5.** Under `half-up`: **2.67**. Under `half-even`: **2.66**, since kept digit 6 is even at the tie.

**Exercise 6.** Per-line rounding: `0.01+0.01+0.01=0.03`. Sum first: `0.005*3=0.015`, rounded once becomes **0.02**.

**Exercise 7.** `1e16+1.0` rounds to `1e16`, then subtracting `1e16` gives 0. Use higher-precision summation like `math.fsum`, compensated summation, or suitable exact representations.

**Exercise 8.** `sqrt(x²+1)` is close to `x`, so subtraction wipes out significant digits. Rewrite:

\[
\sqrt{x^2+1}-x=\frac{1}{\sqrt{x^2+1}+x}.
\]

With \(x=10^8\), value is near \(5\times10^{-9}\). `math.hypot(x, 1.0)` can be used in the denominator to reduce overflow/underflow risk when summing squares.

**Exercise 9.** Relative error over `abs(expected)` is undefined at `expected=0`. Use **absolute tolerance** or a dedicated criterion around 0 accounting for units and required precision.

**Exercise 10.** `Number` has safe integers bounded at \(2^{53}-1\). The given value exceeds this bound and may round. One way to preserve IDs is sending **decimal strings**, then parsing with a suitable integer type such as `BigInt` in JavaScript if integer arithmetic is needed.

**Exercise 11.** Sum is \(1,000,000\times10,000,000=10^{13}\), exceeding 32-bit signed max \(2,147,483,647\). Use a suitable type such as signed 64-bit if all intermediates stay in range. With databases, check both **`SUM`'s return type and the application's receiving type**.

**Exercise 12.** After \(k\) iterations, `total` equals the exact sum of the \(k\) processed amounts and lies in \([0,INT64\_MAX]\). Check beforehand so out-of-range addition is never executed; if exceeded, raise error without breaking the invariant.

**Exercise 13.** Float addition is not strictly associative; parallel schedules yield different grouping orders. Bit-exact matching makes sense when needing reproducibility, reconciliation, or exact verification; for certain scientific apps, grounded tolerances fit better.

**Exercise 14.** One can specify: **reject NaN/infinity** or handle per published policy; **do not average an empty array**, returning an error/`None`; **state units, types, and input ranges**. If skipping missing values, distinguish `NaN` from missing records and specify sample-count calculation.

## 18. Practical Workflow and Self-Check List

When designing any numeric computation in a program, follow this workflow:

1. **Clarify the quantity:** counting, pricing, sensor readings, simulation, or index management?
2. **Define domain and units:** are negative inputs allowed, what range, what output resolution?
3. **Choose representation:** fixed integers, arbitrary integers, decimals, fractions, or binary floats?
4. **Estimate peak intermediate values:** could additions, multiplications, size calculations, unit conversions, or group sums overflow?
5. **Define overflow handling:** reject, widen types, use checked arithmetic, or modulo arithmetic when truly meaningful?
6. **Define rounding:** mode, target digits/units, step of application, and negative-number rules.
7. **Assess numerical stability:** subtracting nearly equal values, adding hugely different scales, or extreme-range calculations?
8. **State correctness criteria:** exact equality or tolerance; if tolerance, what justifies the choice?
9. **Check data pipelines:** are SQL types, JSON, JavaScript, sensor values, and units consistent?
10. **Test edge cases:** \(MIN,MAX\), 0, empty arrays, rounding ties, subnormals, NaN, and infinity.
11. **Compare with references:** use higher precision or independent solvers where possible.
12. **Document execution conditions:** library versions, parallel ordering, machine environment, and error reporting whenever they affect outcomes.

**Arithmetic correctness** does not live inside a formula alone. It depends on **problem specification, representation domain, computation order, rounding rules, and execution environment**. For integers, check overflow and bounds of every intermediate step; for reals, distinguish ideal values from approximations, watch for cancellation, and pick sound error criteria. Across databases, networks, and languages, preserve those commitments end to end. A truly right program is one **correct under its published arithmetic contract**, not one that merely happens to give familiar outputs on a few examples.
