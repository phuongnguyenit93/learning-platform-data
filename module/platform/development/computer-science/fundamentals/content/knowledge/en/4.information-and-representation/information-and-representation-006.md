# Floating-Point Numbers, Representation Error, and Real-Number Comparison Limits

An apparently obvious calculation can produce a surprising result:

~~~python
print(0.1 + 0.2)          # 0.30000000000000004
print(0.1 + 0.2 == 0.3)   # False
~~~

The computer is not adding wrongly in the sense of executing the wrong algorithm. The issue lies in **representing real numbers with a finite number of bits** and **the rounding rules** applied to numbers that cannot be represented exactly. Understanding this prevents bugs in algorithms, data analysis, signal processing, simulations, control systems, and inter-system communication.

This lesson belongs to the **Information and Representation** chapter of **COMPUTER_SCIENCE_FUNDAMENTALS**. It connects information representation with computational thinking, comparison logic, data structures, complexity, and how programs behave across operating systems, networks, databases, and real-world problems.

## 1. Learning Objectives

After completing this lesson, you can:

- Explain why a simple decimal number like `0.1` often has no finite binary representation.
- Distinguish mathematical real numbers, floating-point numbers, and exact decimals under a defined rule.
- Describe the basic structure of IEEE 754 binary32 and binary64, including sign, exponent, significand, and special values.
- Distinguish **representation error**, **operation rounding error**, and **algorithmic error**.
- Recognize precision loss when subtracting nearly equal numbers, adding very large and very small numbers, and summing many values.
- Choose an appropriate comparison method: exact equality, absolute error, relative error, ULP-based comparison, or switching to a different numeric type.
- Properly handle `NaN`, infinity, negative zero, overflow, underflow, and limits when storing/transmitting numbers.

## 2. Mathematical Real Numbers vs. Numbers in Memory

In mathematics, the set of real numbers \(\mathbb{R}\) contains infinitely many values, such as \(\frac{1}{10}\), \(\sqrt{2}\), \(\pi\). A computer with finite memory can store only **a finite set** of bit patterns. Therefore, it cannot represent all real numbers exactly within a fixed finite format.

A program's calculation typically takes the form:

\[
\text{mathematical value}
\longrightarrow
\text{storable representation}
\longrightarrow
\text{operation and rounding}
\longrightarrow
\text{next storable value}.
\]

Floating-point numbers store values in a form similar to scientific notation, but in base 2:

\[
x \approx (-1)^s\times m\times 2^e,
\]

where \(s\) is the sign bit, \(m\) is the *significand*, and \(e\) is the exponent. The \(\approx\) symbol reminds us that the stored value may only **approximate** the value entered by the user.

### 2.1. Why Cannot 0.1 Be Stored Exactly in Finite Binary?

In decimal:

\[
0.1_{10} = \frac{1}{10}.
\]

A finite binary floating-point bit pattern corresponds to a fraction whose denominator is a power of 2 (in reduced form). The fraction \(\frac{1}{10}\) has denominator \(10=2\times5\), containing the factor 5, so it cannot be written as \(\frac{k}{2^n}\) for any finite integers \(k,n\).

Its binary expansion repeats infinitely:

\[
0.1_{10} = 0.00011001100110011\ldots_2.
\]

A fixed-bit format must truncate or round that infinite sequence. Meanwhile, fractions such as \(0.5=\frac12\), \(0.25=\frac14\), \(0.125=\frac18\) have finite binary representations and can be stored exactly if within the format's range.

~~~python
print(0.5 + 0.25 == 0.75)       # True: these values are represented exactly
print(0.1 + 0.2 == 0.3)         # False
print((0.1).hex())              # '0x1.999999999999ap-4'
~~~

The string returned by `float.hex()` displays **exactly** the stored binary value pattern; `p-4` means multiplying by \(2^{-4}\), not a decimal power.

### 2.2. Small Error Does Not Mean Every Calculation Is Wrong

Stored values are completely well-defined binary numbers. Addition, subtraction, multiplication, and division under IEEE 754 typically round the exact result to a nearest representable value. For basic operations under standard rounding mode, the result is a **well-defined operation over the floating-point set**.

Many calculations still yield exact results: `0.5 + 0.25 == 0.75`; many others are accurate enough for practical needs. Assess error based on **data scale, operation sequence, and problem requirements**, rather than assuming every `float` is inherently dangerous.

## 3. IEEE 754 Representation Structure

Many platforms and languages support formats specified by **IEEE 754**, with two common binary formats:

| Component | binary32 (often called `float32`) | binary64 (often called `float64` or `double`) |
|---|---:|---:|
| Total bits | 32 | 64 |
| Sign bit | 1 | 1 |
| Exponent field bits | 8 | 11 |
| Fraction field bits | 23 | 52 |
| Effective significand precision for normal numbers | 24 bits | 53 bits |
| Approximate significant decimal digits | 7 | 15–17 |

This table describes **formats**, not a claim that every language's `float` type uses the same format. On mainstream Python platforms, `float` uses binary64; in C/C++, `float` and `double` typically use binary32 and binary64 respectively, though the specific environment should be checked.

For binary64, the bits are laid out as follows:

~~~text
┌──────┬────────────────┬────────────────────────────────────────────────────┐
│ 1 bit│ 11 bits        │ 52 bits                                            │
│ Sign │ Stored exponent│ Fraction part of significand                       │
└──────┴────────────────┴────────────────────────────────────────────────────┘
~~~

For **normal** numbers in binary64:

\[
x=(-1)^s\times(1.f)_2\times 2^{E-1023},
\quad 1\le E\le2046.
\]

Here \(E\) is the stored exponent field, 1023 is the exponent *bias*, and \((1.f)_2\) has an **implicit** leading 1 bit. Thus, 52 fraction bits provide **53 bits of effective precision**.

### 3.1. Special Values

| Exponent field | Fraction part | Meaning |
|---|---|---|
| Non-zero, not all 1s | Any | Normal number |
| All 0 bits | Non-zero | Subnormal number |
| All 0 bits | All 0 bits | Positive or negative zero |
| All 1 bits | All 0 bits | \(+\infty\) or \(-\infty\) |
| All 1 bits | Non-zero | `NaN` (*Not a Number*) |

Subnormal numbers have an implicit leading bit of 0 instead of 1; in binary64, their values follow:

\[
x=(-1)^s\times(0.f)_2\times 2^{-1022}.
\]

They partially fill the gap near 0, allowing gradual underflow instead of dropping abruptly from the smallest positive normal number to 0.

### 3.2. Practical Range and Limits of binary64

| Quantity | Approximate value |
|---|---:|
| Largest positive finite number | \(1.7976931348623157\times10^{308}\) |
| Smallest positive normal number | \(2.2250738585072014\times10^{-308}\) |
| Smallest positive subnormal number | \(4.94\times10^{-324}\) |
| Spacing from 1 to the next larger binary64 number | \(2^{-52}\approx2.22\times10^{-16}\) |

Related values can be inspected in Python:

~~~python
import sys
import math

print(sys.float_info.max)       # Largest finite float
print(sys.float_info.min)       # Smallest *normal* positive float
print(sys.float_info.epsilon)   # 2**-52, gap from 1.0 to the next float
print(math.ulp(1.0))            # Same gap at 1.0
print(math.nextafter(1.0, math.inf))  # Next float larger than 1.0
~~~

**Do not mistake `sys.float_info.min` for the smallest representable positive number:** it is only the smallest positive **normal** number; subnormal numbers are smaller still.

## 4. Representation Error, Operation Error, and Accumulated Error

### 4.1. Representation Error

When converting a real number \(x\) to a floating-point value \(\widehat{x}\), the absolute error is:

\[
E_{\mathrm{abs}}=|x-\widehat{x}|.
\]

For \(x\ne0\), the relative error can be written as:

\[
E_{\mathrm{rel}}=\frac{|x-\widehat{x}|}{|x|}.
\]

Relative error becomes problematic when \(x=0\) or very close to 0. No single metric suits every situation.

~~~python
from fractions import Fraction

gia_tri_thuc = Fraction(1, 10)
gia_tri_float = Fraction.from_float(0.1)
print(gia_tri_float == gia_tri_thuc)    # False
print(gia_tri_float - gia_tri_thuc)     # Exact rational discrepancy
~~~

`Fraction` lets us compare two rational fractions in this example **without extra binary rounding**. It is unsuitable as an unconditional replacement for all large numeric computations because storage and processing costs can grow significantly.

### 4.2. Rounding Error After Each Operation

Even when individual operands are represented exactly, an operation's result may require rounding:

~~~python
a = 1e16
print(a + 1.0)        # 1e+16: adding 1 is too small to store at this magnitude
print((a + 1.0) - a)  # 0.0, even though mathematically the result is 1
~~~

At magnitude \(10^{16}\), the gap between adjacent binary64 numbers exceeds 1. **Resolution varies with value magnitude**: a format has 53 bits of significand precision, not 53 fixed fractional bits.

### 4.3. Non-Associativity in Floating-Point Arithmetic

In exact arithmetic, \((a+b)+c=a+(b+c)\). With rounding after each operation, this can fail:

~~~python
a, b, c = 1e16, -1e16, 1.0

print((a + b) + c)   # 1.0
print(a + (b + c))   # 0.0
~~~

Evaluation order can alter results; when changing algorithms, parallelizing, or grouping sums differently, rounding errors can change even for algebraically equivalent expressions over the reals.

### 4.4. Loss of Significant Digits When Subtracting Nearly Equal Numbers

Suppose we need to compute:

\[
f(x)=\sqrt{x+1}-\sqrt{x},\quad x\ge0.
\]

For large \(x\), the two square roots are nearly equal, and subtraction can wipe out significant digits due to errors in the operands. Algebraic rewriting gives:

\[
f(x)=\frac{1}{\sqrt{x+1}+\sqrt{x}},
\]

avoiding subtraction of nearly equal values:

~~~python
import math

def truc_tiep(x: float) -> float:
    return math.sqrt(x + 1.0) - math.sqrt(x)

def on_dinh_hon(x: float) -> float:
    return 1.0 / (math.sqrt(x + 1.0) + math.sqrt(x))

print(truc_tiep(1e16))     # 0.0 on standard binary64
print(on_dinh_hon(1e16))   # Approx 5e-9
~~~

This transformation helps for \(x\ge0\), though for extremely large \(x\) one must also account for `x+1.0` not changing value due to rounding; that affects the stabilized expression less in the comparison above, yet input precision semantics still matter. If negative or non-finite values are possible, valid domains must be defined separately.

**Takeaway:** the same mathematical formula can have multiple implementations with different numerical stability. Checking algebraic equivalence is necessary but insufficient to guarantee numerical accuracy.

## 5. Precision, Epsilon, ULP, and Integer Limits

### 5.1. Relative Precision Differs from Absolute Precision

Binary64 has a 53-bit significand, corresponding to roughly 15–17 significant decimal digits in many situations. This is **not** a promise of "15 exact digits after the decimal point" for every number.

Example:

~~~python
print(1.0 + 2**-52 > 1.0)     # True
print(1.0 + 2**-53 == 1.0)    # True on binary64 with round-to-nearest, ties-to-even
~~~

Near \(1\), the step to the next larger number is \(2^{-52}\). Near \(2^{20}\), that spacing grows exponentially; near 0, spacing behaves differently depending on normal vs. subnormal range.

### 5.2. Machine Epsilon and Unit Roundoff

Two quantities are commonly loosely called "epsilon":

- **Machine epsilon** of binary64 as commonly defined in C/Python is the spacing from \(1\) to the next larger floating-point number, equal to \(2^{-52}\).
- **Unit roundoff** in error analysis for round-to-nearest is \(u=2^{-53}\), roughly half of machine epsilon.

Under appropriate assumptions for operations on normal numbers without overflow/underflow, the rounding model is often written:

\[
\operatorname{fl}(a\circ b)=(a\circ b)(1+\delta),\quad |\delta|\le u,
\]

where \(\circ\) is a basic operation and \(\operatorname{fl}\) is the rounded result. This is a conditional **analytical model**, not an unconditional formula for `NaN`, infinity, subnormal outputs, or arbitrary complex computations.

**Do not pick `sys.float_info.epsilon` as a universal comparison tolerance.** It characterizes the format around 1.0; acceptable error depends on measurement units, magnitudes, and calculation steps.

### 5.3. ULP: One Step Between Representable Numbers

**ULP** (*unit in the last place*) usually denotes the spacing between adjacent floating-point numbers at a given magnitude. For positive finite normal numbers within a power-of-two interval, ULP indicates the size of the smallest step change.

~~~python
import math

for x in (1.0, 1e8, 1e16):
    print(x, math.ulp(x))

print(math.nextafter(1.0, math.inf) - 1.0)
# 2.220446049250313e-16 on standard binary64
~~~

When testing well-defined numerical operations, tolerances of a few ULPs relative to a reference value are sometimes used. However, "off by 1 ULP" does not automatically mean physical error is small, and near zero or across signs the metric must be defined carefully.

### 5.4. Large Integers Also Lose Precision When Converted to Float

Binary64 represents every integer in \([-2^{53}, 2^{53}]\) exactly, yet **cannot represent every larger integer exactly**:

~~~python
moc = 2**53

print(float(moc) == float(moc + 1))  # True: two distinct integers map to the same float
print(moc == moc + 1)                # False: Python's int preserves exact precision
~~~

This matters when handling **record IDs, sequence numbers, counters, file sizes, or monetary amounts**. A 64-bit integer passing through a system that decodes all JSON numbers as binary64 can be rounded if it exceeds the exact integer range. When integer identity is mandatory, use an appropriate integer type or an exchange format preserving exact digits, such as strings with explicit validation rules.

## 6. When to Use == and When to Use Approximate Comparison?

### 6.1. Exact Equality Is Sometimes Completely Right

The `==` operator on floating-point numbers checks **equality of two stored values** per language and IEEE 754 rules, excluding special values like `NaN`. It is appropriate when:

- Distinguishing exact stored value patterns or comparing against a constant used as a **sentinel/status value**.
- Testing deterministic outputs that must match a specific representable value, such as direct assignment `0.0`.
- Detecting whether a value changed exactly within a defined workflow.
- Working with small integers that are represented exactly and operations preserving integrality within bounds.

Conversely, if computing \(0.1+0.2\) and expecting mathematical equality with \(0.3\), `==` can mislead. **Choosing a comparison method must start from problem semantics.**

### 6.2. Absolute Error

Given two finite values \(a,b\), one approximate comparison rule is:

\[
|a-b|\le\varepsilon_{\mathrm{abs}}.
\]

This fits when **measurement units are known**, with an acceptable absolute tolerance, especially near 0. For instance, a temperature sensor with ±0.1 °C error may require checking differences against a °C threshold.

Yet an error of 0.1 can be tiny across thousands of kilometers and huge for component dimensions measured in micrometers. Thresholds must come from problem requirements, not guesswork.

### 6.3. Relative Error

Another common rule is:

\[
|a-b|\le\varepsilon_{\mathrm{rel}}\max(|a|,|b|).
\]

It compares error relative to value magnitude. Allowing a 0.01% deviation is a relative condition; a single fixed absolute offset cannot express every scale.

**Problem near 0:** with \(a=0\) and \(b\) a tiny non-zero number, the right-hand side is also tiny, so relative comparison typically fails to treat them as "close" as a user expects. Hence an absolute threshold is usually combined with it.

### 6.4. Combining Absolute and Relative Thresholds

A common formulation is:

\[
\boxed{|a-b|\le\max\big(\varepsilon_{\mathrm{abs}},
    \varepsilon_{\mathrm{rel}}\max(|a|,|b|)\big).}
\]

In Python, `math.isclose` uses this idea for finite numbers:

~~~python
import math

print(0.1 + 0.2 == 0.3)                 # False
print(math.isclose(0.1 + 0.2, 0.3))     # True

# math.isclose defaults to rel_tol=1e-9, abs_tol=0.0
print(math.isclose(0.0, 1e-12))         # False: non-zero, absolute tol is 0
print(math.isclose(
    0.0, 1e-12,
    rel_tol=1e-9,
    abs_tol=1e-12,
))                                       # True
~~~

Choosing `abs_tol=1e-12` here only illustrates API usage; in real applications, base it on permitted error in the physical unit. For timings in seconds, base tolerance on sensor accuracy, sampling interval, and product requirements.

**Conditions:** `rel_tol` and `abs_tol` must be non-negative; `rel_tol` should be less than 1 for `math.isclose` to behave meaningfully as a standard relative check. Both tolerances should be documented in the program or test specification.

### 6.5. Why Does No Single Tolerance Fit All Cases?

Consider these scenarios:

| Situation | Comparison Consideration |
|---|---|
| User IDs stored as integers | Exact equality, no tolerance |
| Sensor coordinates with meter-level error | Absolute error matching sensor accuracy, optionally with ratio |
| Simulation outputs spanning \(10^{-12}\) to \(10^{12}\) | Typically combine absolute and relative thresholds per quantity |
| Money requiring exactness to a defined unit | Integer smallest units or decimal with explicit rounding rules |
| Testing numerical ops to machine-level difference | ULP-based bounds where aligned with goal |

What counts as "close" in one problem may be unacceptable in another. **Tolerance belongs to business specifications and numerical error analysis**, not a fixed property of `float`.

### 6.6. "Approximately Equal" Is Not an Equivalence Relation

A tolerance rule may be symmetric yet **not transitive**:

~~~python
import math

a, b, c = 0.0, 0.09, 0.18

print(math.isclose(a, b, abs_tol=0.1, rel_tol=0.0))  # True
print(math.isclose(b, c, abs_tol=0.1, rel_tol=0.0))  # True
print(math.isclose(a, c, abs_tol=0.1, rel_tol=0.0))  # False
~~~

Therefore, never use arbitrary tolerance checks to define hash table keys, set deduplication, data grouping, or sort order. That can create order-dependent results. If measurements must be bucketed, choose an explicit **partitioning or quantization** rule, such as rounding to a fixed unit after defining bin boundaries.

## 7. Special Values: NaN, Infinity, and Negative Zero

### 7.1. NaN Does Not Equal Itself

`NaN` (*Not a Number*) typically arises when an operation has no standard real result, such as `0.0 / 0.0` under IEEE 754 rules (note that in Python, this division raises `ZeroDivisionError`; not all languages return `NaN` directly).

~~~python
import math

nan = float("nan")
print(nan == nan)                # False
print(nan != nan)                # True
print(math.isnan(nan))          # True
print(math.isclose(nan, nan))    # False
~~~

Never check for `NaN` with `x == float("nan")`: it fails to detect `NaN`. Use the dedicated `math.isnan(x)` function or the language's equivalent mechanism.

`NaN` also breaks normal arithmetic ordering: `nan < 5`, `nan > 5`, and `nan == 5` are all false. If a list can contain `NaN`, the program needs an explicit filtering, replacement, or sorting policy; never assume normal numeric sorting remains meaningful.

### 7.2. Infinity

Floating-point has two signed infinities:

~~~python
import math

duong_vo_cuc = float("inf")
am_vo_cuc = float("-inf")

print(math.isinf(duong_vo_cuc))                     # True
print(duong_vo_cuc > 1e300)                         # True
print(math.isclose(duong_vo_cuc, duong_vo_cuc))     # True
print(math.isclose(duong_vo_cuc, am_vo_cuc))        # False
~~~

In `math.isclose`, infinities are considered close only if they are **identical**; `NaN` is not close to any value. When validating input bounds, use `math.isfinite(x)` to reject both `NaN` and infinity.

### 7.3. Positive Zero and Negative Zero

IEEE 754 includes both \(+0\) and \(-0\), which compare equal yet have opposite sign bits:

~~~python
import math

print(0.0 == -0.0)                    # True
print(math.copysign(1.0, -0.0))       # -1.0
~~~

The sign bit of zero can affect the sign of infinity or certain functions in systems allowing those operations. When designing protocols or algorithms, do not assume both zeros behave identically under **every** observation, even though they satisfy `==`.

### 7.4. Overflow and Underflow

- **Overflow:** a finite mathematical result exceeds the largest representable value in the format. Depending on the operation and environment, this yields infinity or an exception.
- **Underflow:** a mathematically non-zero result is too small for normal representation, becoming subnormal or rounding to 0.
- **Loss of precision:** the result stays finite, but low-order bits no longer preserve desired information.

~~~python
import math

rat_nho = 5e-324
print(rat_nho > 0.0)       # True on standard binary64: subnormal number
print(rat_nho / 2.0)       # 0.0: rounded to zero
print(math.isfinite(1e308))  # True
~~~

When computing ratios or probabilities, a tiny value collapsing to 0 can completely alter program logic. Some probabilistic algorithms use **log-probabilities** to prevent products of many small numbers from underflowing.

## 8. Choosing the Right Numeric Type and Algorithm

Floating-point fits measurements, simulations, graphics, and computations needing wide dynamic range with controlled error. Yet no single numeric type suits every goal.

### 8.1. Integers, Decimal, and Fraction

| Need | Choice to Consider | Points to Watch |
|---|---|---|
| Counters, indices, IDs | Integer `int` or wide-enough integer type | Avoid converting to `float` if all digits must stay exact |
| Money in smallest unit | Integer in defined base unit | Watch type limits and conversion rules |
| Money or decimal rules | Decimal type like `Decimal` | Specify precision and rounding mode |
| Exact rational fractions | `Fraction` or numerator–denominator pair | Numerator and denominator can grow very rapidly |
| Measurements, numerical simulations | `float64` / `float32` as needed | Analyze error, range, and performance |
| Large values needing high precision | Arbitrary-precision arithmetic libraries | Higher compute and storage cost |

In Python, `decimal.Decimal` stores decimal values like `0.1` exactly when constructed from a **decimal string**:

~~~python
from decimal import Decimal, ROUND_HALF_UP

a = Decimal("0.1")
b = Decimal("0.2")
print(a + b == Decimal("0.3"))        # True

# Avoid constructing Decimal from a float that is already rounded:
print(Decimal(0.1) == Decimal("0.1")) # False

tien = Decimal("2.675")
print(tien.quantize(
    Decimal("0.01"),
    rounding=ROUND_HALF_UP,
))                                      # 2.68
~~~

`Decimal` does not give infinite precision to every operation: decimal division with non-terminating results still needs a **precision and rounding context**. What matters is that decimal rules are explicitly expressed and controlled.

Example for exact fractional ratios:

~~~python
from fractions import Fraction

x = Fraction(1, 10)
y = Fraction(2, 10)

print(x + y == Fraction(3, 10))  # True
~~~

If the goal is financial calculation under business policy, designers must also specify *per-line vs. total rounding*, *rounding mode*, and *when currency/unit conversion happens*. Picking `Decimal` without business rules does not guarantee right answers.

### 8.2. Rounding Rules for Display

**Stored value**, **displayed value**, and **decision-making value** can differ.

~~~python
x = 0.1 + 0.2

print(x)               # 0.30000000000000004
print(f"{x:.2f}")      # '0.30': display formatting only
print(x == 0.3)        # False: stored value unchanged

print(round(2.5))      # 2: round half to even
print(round(3.5))      # 4
print(round(2.675, 2)) # 2.67 on standard binary64
~~~

Python's `round` uses round-half-to-even for exact ties; `2.675` is not stored exactly in binary64, so the value passed to `round` differs slightly from the decimal number a reader imagines.

Never use display formatting like `f"{x:.2f}"` and assume subsequent calculations are exact to two decimal places. If business logic requires rounding, perform explicit contractual rounding.

## 9. Reducing Error in Summation and Numerical Computation

### 9.1. Naive Float Summation Can Lose Small Numbers

~~~python
import math

gia_tri = [1e16, 1.0, -1e16]

print(sum(gia_tri))       # 0.0
print(math.fsum(gia_tri)) # 1.0
~~~

The mathematical sum is 1. Yet adding sequentially, `1e16 + 1.0` rounds to `1e16`, erasing information about 1 before subtracting `1e16`. `math.fsum` uses a higher-accuracy summation strategy for finite floats, typically giving far more reliable results than `sum` when magnitudes vary widely or cancellation occurs.

### 9.2. Error Compensation via Kahan Summation

A classic technique in numerical analysis is **Kahan compensated summation**. It keeps a compensation variable for low-order bits lost during addition:

~~~python
def tong_kahan(values: list[float]) -> float:
    tong = 0.0
    bu = 0.0

    for x in values:
        y = x - bu
        t = tong + y
        bu = (t - tong) - y
        tong = t

    return tong
~~~

Kahan summation improves accuracy in many situations, especially when accumulating many small numbers. However, it does not guarantee exactness for **every ordering and sequence**, particularly under severe cancellation or overflow. `math.fsum` can be preferable where available.

Reordering additions, using compensated summation, using higher precision, or rewriting formulas are **distinct techniques**. Their effectiveness should be evaluated on realistic data and target error bounds.

### 9.3. Avoiding Numerically Unstable Operations

Warning signs to revisit an expression:

- Subtracting two nearly equal values when preserving their small difference matters.
- Adding a tiny value to a huge value and expecting to recover the small value later.
- Multiplying many tiny probabilities until the product underflows to 0.
- Summing huge numbers so the total overflows before dividing or normalizing.
- Using exact equality to terminate an iterative convergence loop.

For example, instead of waiting for `x == target` in an iterative method, use stopping criteria based on **target tolerance**, **step change**, or **maximum iterations**. Stopping logic must also handle `NaN`, infinity, or non-convergence.

## 10. Connections to Systems, Data, and Protocols

### 10.1. Databases: Column Type Determines Precision

Many database engines distinguish **approximate** types like `REAL`/`FLOAT`/`DOUBLE PRECISION` from **exact decimal** types like `DECIMAL`/`NUMERIC`. Specifics depend on the DBMS.

For example, a financial design might use `DECIMAL(18,2)` when supported and semantically fitting. This means the application defines 18 total digits and 2 fractional digits, while verifying rounding rules, out-of-range errors, and how drivers convert values.

Filtering a `FLOAT` column with `WHERE measured_value = 0.3` can return unexpected matches or misses if data resulted from approximate arithmetic. If tolerance-based matching is needed, specify criteria in measurement units and consider query performance, indexing, and `NULL` handling.

### 10.2. Networks: Agreeing on Representation in Transit

JSON has a syntactic *number* type, yet different languages decode it into different numeric types. Some consumers parse JSON numbers into binary64; integers exceeding the exact integer range can lose digits if converted to `float`.

An API specification should answer:

1. Is the field an **integer identifier**, an **approximate measurement**, or a **monetary amount**?
2. Are there magnitude limits and decimal place limits?
3. Do sender and receiver share consistent type conversion rules?
4. Are `NaN` and infinity allowed? In **standard JSON**, they have no corresponding literals.
5. If rounding applies, who rounds, at which step, and by which rule?

~~~python
import json
import math

# Disallow non-standard NaN/Infinity in JSON output:
try:
    json.dumps({"value": math.nan}, allow_nan=False)
except ValueError:
    print("Cannot encode NaN as a standard JSON number")
~~~

Binary protocols must likewise specify bit count, byte order, decoding rules, and special-value handling. Two systems both calling a field "double" is insufficient to assume the exchange format is fully specified.

### 10.3. Operating Systems, CPUs, and Reproducibility

Processors may apply arithmetic optimizations such as fused multiply-add (FMA), SIMD vector instructions, or operation reordering under certain optimization levels. Distributing computations across threads can also change summation order.

IEEE 754 establishes foundational rules, yet results of **a complex program** are not always bit-identical across compilers, flags, libraries, architectures, or optimization settings. If reproducibility is required:

- Specify numeric types and rounding modes.
- Control algorithm versions, operation ordering, and reduction strategies.
- Clarify whether small discrepancies are acceptable or bit-exactness is required.
- Record input data and execution environment configuration during testing.
- Build tests matching the actual level of guarantee needed.

## 11. Workflow for Choosing a Numerical Strategy

When a problem involves real-number computation, follow these steps:

1. **Identify data nature:** measurement, currency, identifier, ratio, or mathematical value?
2. **Define input domain:** upper/lower bounds, are negatives, 0, missing data, `NaN`, or infinity permitted?
3. **Determine acceptable error:** absolute error in units, relative error, or exactness to smallest unit?
4. **Choose representation:** integer, decimal, rational fraction, binary32/binary64, or arbitrary precision.
5. **Inspect the algorithm:** near-equal subtractions, long loops, adding mismatched magnitudes, overflow/underflow risks.
6. **Choose comparison rule:** exact equality if required, or justified tolerance with explicit handling near 0.
7. **Define outputs:** type, unit, rounding rule, displayed digits, and out-of-range error behavior.
8. **Test edge cases:** very large, very small, negative, near 0, decision boundaries, `NaN`, and infinity.
9. **Assess reproducibility:** must results match across systems and execution orders?

**Never pick a tolerance just because the problem uses `float`.** A sensor reading 0.000001 units might be meaningful or pure noise depending on units and hardware. Combine representation error with measurement error and usage requirements.

## 12. Guided Practice Exercises

### Exercise 1 — Exactly Representable Numbers

Among the decimal numbers `0.125`, `0.1`, `0.5`, and `0.2`, which have finite binary representations?

**Solution hint:** `0.125 = 1/8` and `0.5 = 1/2` have denominators that are powers of 2, so they terminate. `0.1 = 1/10` and `0.2 = 1/5` have reduced denominators containing factor 5, so their binary expansions are infinite.

### Exercise 2 — Finding a Comparison Bug

The code below may fail to print "threshold reached" even when the decimal sum a reader expects is 0.3:

~~~python
diem = 0.1 + 0.2
if diem == 0.3:
    print("threshold reached")
~~~

**Task:** Propose an approximate comparison and explain why tolerance must fit the context.

**Solution hint:** Use `math.isclose(diem, 0.3, rel_tol=..., abs_tol=...)` after specifying accuracy requirements. When making a **one-sided threshold** decision like "greater than or equal to", do not blindly swap `>=` for `isclose`: explicitly define how the tolerance band around the boundary is handled, as it changes classification.

### Exercise 3 — Summation

In exact arithmetic:

\[
10^{16}+1-10^{16}=1.
\]

Why might `sum([1e16, 1.0, -1e16])` return `0.0`? Name an improvement.

**Solution hint:** `1e16+1.0` rounds to `1e16` because 1 is smaller than the representable spacing at that scale. Use `math.fsum`, compensated summation, or a higher-precision/exact numeric structure depending on the goal.

### Exercise 4 — Comparing Near Zero

Why does `math.isclose(0.0, 1e-12)` return `False` by default, while `math.isclose(0.0, 1e-12, abs_tol=1e-12)` returns `True`?

**Solution hint:** `abs_tol` defaults to 0; when one operand is 0, a purely relative tolerance cannot treat a non-zero value as close. `abs_tol` adds an absolute margin around 0. Do not take this as a reason to use `1e-12` blindly for every problem.

### Exercise 5 — Detecting NaN

A filter checks:

~~~python
if x == float("nan"):
    print("invalid data")
~~~

Why does this fail? How should it be fixed?

**Solution hint:** `NaN` does not equal itself, so `==` never detects `NaN`. Use `math.isnan(x)` to detect `NaN`; if the problem accepts only finite numbers, use `math.isfinite(x)` after validating type.

### Exercise 6 — Distinguishing Real Numbers from Money

A payment service stores amounts as `float` and checks whether totals equal `0.0` after many additions and subtractions.

**Task:** Identify two risks and propose a revised specification.

**Solution hint:** Arithmetic can accumulate rounding errors causing exact equality checks to misfire, and badly timed rounding can skew monetary totals. Specify the smallest unit and use integers or decimal numbers with explicit rounding rules. Also specify value ranges and behavior for negative amounts, type overflow, or currency conversion.

### Exercise 7 — Transitivity of Approximate Equality

Given `a=0`, `b=0.09`, `c=0.18`, and absolute tolerance 0.1. If `a` is close to `b` and `b` is close to `c`, is `a` necessarily close to `c`?

**Solution hint:** No. The differences are `0.09`, `0.09`, and `0.18` respectively. This shows you cannot arbitrarily use approximate comparison as an equivalence relation to group values in sets or hash tables.

## 13. Mistakes to Avoid

| Common Mistake | Better Practice |
|---|---|
| Thinking 0.1 stores exactly because it has one decimal digit | Check binary expansion; understand power-of-two denominators |
| Using `==` to test every computed result | Pick exact vs. approximate comparison based on contract |
| Picking `epsilon=1e-9` for all values | Combine absolute error, relative error, and data domain |
| Using tolerance for IDs or unique keys | Use exact/integer representations for identifiers |
| Using `NaN == NaN` to detect bad data | Use `math.isnan`/`math.isfinite` |
| Thinking 2-digit display formatting alters the stored number | Separate formatting, computation, and rounding rules |
| Thinking `float64` has 15 digits after the decimal point | Understand 53 significand bits and **significant** digits |
| Thinking changing addition order always preserves results | Consider rounding, cancellation, and accurate summation |
| Converting very large integer IDs to `float` | Keep integer types or transmit as constrained strings |
| Assuming `Decimal` alone guarantees valid financial results | Specify rounding timing, rounding mode, bounds, and units |

## 14. Core Takeaways

Ask four questions for every real-number computation:

1. **Representation:** can the mathematical value be stored exactly in the chosen numeric type?
2. **Computation:** which operations cause rounding, digit cancellation, or exceed limits?
3. **Comparison:** does the decision require exact equality, closeness by absolute error, or closeness by ratio?
4. **Specification:** what precision is required, in what unit, and how must special cases be handled?

Floating-point is a powerful tool when representing wide dynamic ranges efficiently. Using it properly requires understanding **finite-arithmetic limits** and selecting operations, algorithms, and comparisons aligned with requirements. That is foundational for writing programs with trustworthy results in algorithms, operating systems, networks, databases, and real-world applications.
