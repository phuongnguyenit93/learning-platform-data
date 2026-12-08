# Investigating Integer Overflow, Floating-Point Error, and Unicode Encoding

A program can **have zero syntax errors, run normally, and still produce wrong data**. An integer exceeding its representation range can turn into a different value; simple decimal addition can yield an inexact result; two visually identical strings can have different bytes and Unicode code points. All of these situations stem from how computers **represent information in bits**.

In the **Fundamentals Practice** chapter of **COMPUTER_SCIENCE_FUNDAMENTALS**, this lesson investigates three groups of phenomena: **integer overflow**, **floating-point rounding error**, and **Unicode encoding**. Learners will predict outcomes, run small experiments, explain results using bit-level representation models, and choose appropriate handling across algorithms, operating systems, files, networks, and databases.

Code samples use **Python 3** and the standard library only. Results are stated under Python 3 semantics; when comparing with C, Java, or JavaScript, pay attention to each language's data type rules. The prefixes **`0b`** and **`0x`** denote binary and hexadecimal literals respectively; **`U+...`** denotes a Unicode code point.

## 1. Objectives and Investigation Principles

After this lesson, you should be able to:

1. Determine the representation range of **signed** and **unsigned** integers of fixed bit width, and predict values when arithmetic exceeds the range under a given rule.
2. Distinguish overflow in fixed-width integers from Python's `int`; recognize where range checks or suitable numeric types are needed.
3. Explain why certain decimal values cannot be represented exactly in binary floating-point; distinguish representation error, rounding error, and loss of significance during arithmetic.
4. Choose appropriate approaches for approximate comparison, summation, and exact currency storage depending on precision requirements.
5. Distinguish **user-perceived characters**, **Unicode code points**, **UTF-16 code units**, and **UTF-8 bytes**; explain why string lengths can differ.
6. Perform UTF-8 encoding/decoding, Unicode normalization, and design test cases for Vietnamese text.
7. Connect representation bugs to inputs from files, JSON/APIs, databases, and software testing.

**Consistent method:** record **predicted results before running**, compare with observed execution, and explain discrepancies from bit representations or encoding rules. Do not generalize a single Python behavior to all programming languages.

## 2. From Bits to Data: Same Bits, Different Interpretations

A **bit** has two states: 0 and 1. With **n bits**, there are at most `2^n` distinct bit patterns. However, **bit patterns alone do not define meaning**: the exact pattern `11111111` can represent unsigned 255, two's complement signed −1, or part of some other binary payload.

| Interpretation | Key Question | Example |
|---|---|---|
| n-bit unsigned integer | What is the range? | 8 bits: 0 to 255 |
| n-bit signed two's complement | How does the highest bit affect sign? | 8 bits: −128 to 127 |
| Floating-point number | How many bits go to sign, exponent, and significand? | binary64 typically uses 64 bits |
| Text byte sequence | Which encoding decodes the bytes? | UTF-8 encodes `é` in two bytes |

When data travels over a network or is saved to a file, programs must agree on **numeric types, bit widths, byte order if applicable, character encodings, and validation rules**. Missing any of these conventions can turn valid bytes into misinterpreted values.

## 3. Experiment A — 8-Bit Integer Overflow

### 3.1. Representation Ranges

For an **n-bit unsigned** integer, the range is:

\[
0 \le x \le 2^n - 1.
\]

For an **n-bit signed two's complement** integer, the range is:

\[
-2^{n-1} \le x \le 2^{n-1} - 1.
\]

Examples for n = 8 and n = 16:

| Representation | Minimum Value | Maximum Value | Number of Values |
|---|---:|---:|---:|
| 8-bit unsigned | 0 | 255 | 256 |
| 8-bit signed, two's complement | −128 | 127 | 256 |
| 16-bit unsigned | 0 | 65,535 | 65,536 |
| 16-bit signed, two's complement | −32,768 | 32,767 | 65,536 |

Note: these are the **mathematical ranges of the representations**, not rules specifying what a program does when arithmetic exceeds them. Some environments raise an error, some saturate at the boundary, some wrap modulo `2^n`, and in some languages certain overflows invoke undefined behavior.

### 3.2. Two Boundary Scenarios

Under an **8-bit unsigned modulo-256 addition** model:

~~~text
  11111111     (255)
+ 00000001     (  1)
-----------
1 00000000     (256 if 9 bits are kept)
  00000000     (  0 if only low 8 bits are kept)
~~~

Since `256 mod 256 = 0`, the 8-bit result is **0**. This is **wraparound**. For 250 + 10, the mathematical sum is 260, and the stored 8-bit value is `260 mod 256 = 4`.

For an **8-bit signed two's complement** integer, the pattern `01111111` represents 127. Under **8-bit wraparound**, adding 1 produces `10000000`, which is **−128**:

~~~text
01111111  =  127
00000001  =    1
----------------
10000000  = -128 (8-bit two's complement)
~~~

Similarly, 120 + 15 = 135 exceeds 127. The low eight bits of 135 are `10000111`; interpreted in two's complement, that is **−121** (135 − 256).

**Do not confuse this simulation with every language's rules:** signed integer overflow in C can cause *undefined behavior*; 32-bit `int` in Java wraps via two's complement; Python's `int` dynamically expands bits as needed and does not wrap at 8 bits.

### 3.3. Controlled Simulation in Python

Python has no built-in `uint8` type for standard arithmetic. We can **explicitly simulate** modulo arithmetic and two's complement interpretation:

~~~python
WIDTH = 8
MOD = 1 << WIDTH          # 256
MASK = MOD - 1            # 255


def unsigned8(value: int) -> int:
    return value & MASK


def signed8(value: int) -> int:
    bits = value & MASK
    return bits if bits < 128 else bits - MOD


print(255 + 1)            # 256: regular Python integer
print(unsigned8(255 + 1)) # 0: simulated 8-bit unsigned wraparound
print(signed8(127 + 1))   # -128: simulated 8-bit two's complement
print(signed8(120 + 15))  # -121

assert unsigned8(250 + 10) == 4
assert signed8(-128 - 1) == 127
~~~

The operation **`& MASK`** keeps the low 8 bits of an integer. `signed8` takes that same bit pattern and maps patterns 128..255 to the negative range. This is an **educational model**, not evidence that Python integer addition overflows.

### 3.4. Validating Errors Instead of Allowing Wraparound

In systems counting quantities, computing money, managing accounts, or allocating resources, wraparound can invert business meaning. For instance, quantity 255 incremented by 1 becoming 0 could be misread as zero demand.

Another policy is **overflow detection and rejection**:

~~~python
UINT8_MIN = 0
UINT8_MAX = 255


def checked_add_u8(a: int, b: int) -> int:
    if not (UINT8_MIN <= a <= UINT8_MAX):
        raise ValueError("a is outside uint8 range")
    if not (UINT8_MIN <= b <= UINT8_MAX):
        raise ValueError("b is outside uint8 range")

    result = a + b
    if result > UINT8_MAX:
        raise OverflowError("Sum exceeds uint8 limit")
    return result


assert checked_add_u8(100, 150) == 250
# checked_add_u8(250, 10) will raise OverflowError
~~~

When using fixed-width integers in other languages, verify overflow semantics per **specific type and operation**. At protocol boundaries, limits must be explicit: an 8-bit field cannot store 256 directly without changing the format.

### 3.5. Integer Boundary Matrix

| Input | Mathematical Result | 8-Bit Unsigned Wraparound | 8-Bit Signed Wraparound |
|---|---:|---:|---:|
| 127 + 0 | 127 | 127 | 127 |
| 127 + 1 | 128 | 128 | −128 |
| 255 + 1 | 256 | 0 | 0 |
| 250 + 10 | 260 | 4 | 4 |
| 0 − 1 | −1 | 255 | −1 |
| −128 − 1 | −129 | 127 | 127 |

**Reading the table:** the two wraparound columns show how the **low 8 bits** of the mathematical result are interpreted. Some inputs exceed the initial domain of `uint8` or `int8` (e.g., 255 for `int8`, −128 for `uint8`), so this is a **bit-pattern simulation table**; a range-checking API like `checked_add_u8` rejects out-of-domain inputs before addition.

### 3.6. Connection to Language Numeric Types

| Environment | Key Fact to Remember |
|---|---|
| Python 3 `int` | Arbitrary-precision integer limited by memory; no 8/32/64-bit wraparound on normal integer addition |
| Java `int` | 32-bit signed; standard addition wraps modulo two's complement |
| C `unsigned` | Unsigned integer operations wrap modulo `2^n` for the type width |
| C `signed int` | Signed overflow is *undefined behavior* in standard cases; never assume wraparound |
| JavaScript `Number` | Uses binary64 floating-point; large integers are not all exact; treat only integers within the safe range as exact |
| JavaScript `BigInt` | Supports arbitrary-precision integers up to memory limits; conversions and mixing with `Number` need explicit handling |

For instance, in JavaScript, **`Number.MAX_SAFE_INTEGER = 2^53 - 1`**; this is an **integer precision limit**, not the largest value `Number` can represent. The next floating-point experiment explains why.

## 4. Experiment B — Why Is 0.1 + 0.2 Different from 0.3?

### 4.1. Floating-Point Representation

Binary floating-point stores an approximation using **sign, significand, and exponent**. **IEEE 754 binary64** typically allocates 1 sign bit, 11 exponent bits, and 52 fraction bits for the significand (roughly 53 bits of effective significand precision for normal numbers).

Many decimal fractions have **non-terminating repeating** binary expansions. For example, **0.1** cannot be written with a finite number of base-2 bits. Thus `0.1` in Python is the **closest representable binary64 value** under rounding rules, not the exact fraction 1/10.

~~~python
print(0.1 + 0.2)          # 0.30000000000000004
print(0.1 + 0.2 == 0.3)   # False
print(0.3)                # 0.3 (concise display representation)
print(format(0.1, ".17g")) # 0.10000000000000001
~~~

Printing `0.3` uses Python's shortest human-readable representation for that float. It **does not mean** the stored value equals 3/10 exactly.

### 4.2. Representation Error, Rounding Error, and Loss of Significance

Three related but distinct phenomena:

- **Representation error:** the input value does not belong to the finite set of representable binary floats; e.g., 0.1.
- **Arithmetic rounding error:** the exact result of an operation must be rounded to a representable binary64 value; errors can accumulate.
- **Loss of precision in arithmetic:** when adding numbers of vastly different magnitudes or subtracting nearly equal numbers, small details can vanish.

~~~python
print(sum([0.1] * 10))          # 0.9999999999999999

large = 1e16
print((large + 1.0) - large)    # 0.0, not 1.0
print(float(2**53) == float(2**53 + 1))  # True
~~~

When adding 1.0 to `1e16`, binary64 lacks sufficient precision at that scale to retain a change of 1; the sum rounds back to `1e16`, so the subsequent subtraction returns 0.0. This illustrates **information lost prior to subtraction**.

### 4.3. Context-Appropriate Approximate Comparison

Rather than asking whether two floating-point results are **bit-for-bit equal**, we usually ask whether their difference falls within an **acceptable tolerance**.

~~~python
import math

actual = 0.1 + 0.2
expected = 0.3

print(actual == expected)  # False
print(math.isclose(actual, expected,
                   rel_tol=1e-9, abs_tol=1e-12))  # True

assert math.isclose(actual, expected,
                    rel_tol=1e-9, abs_tol=1e-12)
~~~

`rel_tol` controls relative tolerance scaled by number magnitude; `abs_tol` provides an absolute floor, crucial when comparing near **0**. No single tolerance pair fits all domains: graphics, sensors, accounting, and scientific computing require very different tolerances.

**Do not use `math.isclose` to replace business rules requiring exact equality**, such as item counts, identifiers, or monetary amounts in minor integer units.

### 4.4. More Stable Summation and Exact Currency

With floats, summation order and accumulation method affect error:

~~~python
import math
from decimal import Decimal

values = [0.1] * 10
print(sum(values))                   # 0.9999999999999999
print(math.fsum(values))             # 1.0

price_a = Decimal("0.1")
price_b = Decimal("0.2")
print(price_a + price_b)             # Decimal('0.3')

# Avoid Decimal(0.1) if you intend exact decimal 0.1:
# it converts the already-rounded binary float into Decimal.
~~~

`math.fsum` typically produces a more accurate sum than `sum` over many floats, though it **does not turn binary64 into exact decimal arithmetic for all operations**. For money, choose either integer minor units (e.g., cents or whole-unit VND if business rules use integer currency units) or `decimal.Decimal` constructed from **decimal strings**, along with explicit decimal-place and rounding rules.

`Decimal` uses finite precision per its context; divisions like 1/3 still require rounding. Thus "using Decimal" does not replace **specifying rounding rules**.

### 4.5. Special Values

IEEE 754 also defines **infinity** (`inf`), **Not-a-Number** (`NaN`), and **signed zero** (+0.0, −0.0).

~~~python
import math

nan = float("nan")
infinity = float("inf")

assert nan != nan
assert math.isnan(nan)
assert math.isinf(infinity)
assert not math.isfinite(infinity)
assert 0.0 == -0.0
~~~

`NaN` is unequal even to itself, so use `math.isnan` to detect it. An `inf` or `NaN` can propagate through calculations without producing useful answers. If an API accepts only finite numbers, validate with `math.isfinite` first.

### 4.6. Floating-Point Test Matrix

| Experiment | What to Observe | Conclusion |
|---|---|---|
| `0.1 + 0.2 == 0.3` | `False` | Exact equality is unsuitable for arbitrary binary64 arithmetic |
| `math.isclose(0.1 + 0.2, 0.3)` | `True` with default tolerance | Approximate comparison works with justified tolerances |
| `sum([0.1] * 10)` | `0.9999999999999999` | Rounding errors can accumulate |
| `math.fsum([0.1] * 10)` | `1.0` | Accumulation algorithm affects error |
| `(1e16 + 1.0) - 1e16` | `0.0` | Small deltas can be absorbed and lost |
| `Decimal("0.1") + Decimal("0.2")` | `Decimal('0.3')` | Decimal representation suits certain business domains better |
| `float("nan") == float("nan")` | `False` | NaN requires dedicated checks |

## 5. Experiment C — Unicode, UTF-8, and String Length

### 5.1. Unicode Is Not the Same as UTF-8

**Unicode** is an abstract character standard assigning **code points** such as `U+0041`, `U+00E9`, or `U+1F642` to characters and text elements. **UTF-8** is an **encoding** that translates sequences of Unicode code points into byte sequences.

A character may be represented by **one code point**, yet a character perceived by a user can consist of **multiple code points** (such as a base letter plus combining mark, composite emoji, or country flag). That is the concept of a **grapheme cluster**.

Units to distinguish:

| Unit | Meaning | Common Confusion |
|---|---|---|
| Byte | 8-bit storage/transmission unit | `é` takes 2 bytes in UTF-8 |
| Unicode code point | Abstract value like `U+00E9` | Precomposed `é` is 1 code point |
| UTF-16 code unit | 16-bit unit in UTF-16 | `🙂` takes 2 code units (surrogate pair) |
| Grapheme cluster | A display unit a reader considers one character | `e` + combining acute accent usually renders as `é` |
| Glyph | Concrete shape selected by font and renderer | One cluster may render via one or multiple glyphs |

**`len(str)` in Python counts Unicode code points**, not UTF-8 bytes and not grapheme clusters. Conversely, JavaScript string `length` counts **UTF-16 code units**, so the same emoji can have length 1 in Python and 2 in JavaScript.

### 5.2. UTF-8: Variable Byte Count per Code Point

UTF-8 uses **1 to 4 bytes** per valid Unicode scalar value. ASCII characters in 0–127 share the exact same byte values as ASCII, making ASCII a compatible subset of UTF-8.

| Text | Code Point | UTF-8 Bytes (hex) | UTF-8 Byte Count |
|---|---|---|---:|
| `A` | U+0041 | `41` | 1 |
| `é` | U+00E9 | `c3 a9` | 2 |
| `ế` | U+1EBF | `e1 ba bf` | 3 |
| `🙂` | U+1F642 | `f0 9f 99 82` | 4 |

Test in Python:

~~~python
samples = ["A", "é", "ế", "🙂"]

for text in samples:
    print(repr(text), len(text), len(text.encode("utf-8")),
          text.encode("utf-8").hex())

# 'A' 1 1 41
# 'é' 1 2 c3a9
# 'ế' 1 3 e1babf
# '🙂' 1 4 f09f9982
~~~

Limiting input to "at most 20 characters" in the UI is not equivalent to "at most 20 bytes" in storage or wire protocols. Length rules must state **which unit is counted**.

### 5.3. Two Ways to Form the Same Accented Character

Visually identical text can have **two code-point representations**:

- **Precomposed:** `é` is U+00E9.
- **Decomposed:** `e` U+0065 followed by combining acute accent U+0301.

In Python, a string may hold combining code points even though only a single accented letter appears on screen.

~~~python
import unicodedata

composed = "café"
decomposed = "cafe\u0301"

print(composed == decomposed)  # False (unnormalized)
print(len(composed))           # 4 code points
print(len(decomposed))         # 5 code points

print(composed.encode("utf-8").hex())   # 636166c3a9
print(decomposed.encode("utf-8").hex()) # 63616665cc81

normalized = unicodedata.normalize("NFC", decomposed)
print(normalized == composed)  # True
~~~

**NFC** (Normalization Form C) normalizes via canonical composition, typically producing precomposed forms where available. **NFD** decomposes via canonical equivalence. Normalization is helpful when storing and comparing names, search text, or keys arriving from diverse input sources.

**Not every visually similar pair becomes equal after NFC.** Cases involving homoglyphs, casing, compatibility variants, or language-specific distinctions require explicit comparison policies. `NFKC` merges compatibility distinctions as well and should not be applied indiscriminately if verbatim distinctions matter.

### 5.4. One Displayed Character Can Span Many Code Points

For example, `👩‍💻` typically renders as a single "technologist" emoji, yet consists of **three code points**: woman, zero-width joiner, and laptop.

~~~python
emoji = "👩‍💻"

print(len(emoji))                  # 3 code points
print(len(emoji.encode("utf-8")))  # 11 bytes
~~~

To count **user-perceived clusters** generally, you need the Unicode grapheme cluster segmentation algorithm and appropriate library support. Python's `len()` does not perform this segmentation. Furthermore, composite emoji rendering varies across devices and fonts.

### 5.5. Encoding and Decoding Across Files or Networks

In the text processing model:

~~~text
Unicode string inside program
     |
     | encode("utf-8")
     v
Byte sequence saved to file / sent over network
     |
     | decode("utf-8")
     v
Unicode string inside program
~~~

Test round-trip conversion:

~~~python
message = "Xin chào, Việt Nam 🙂"

encoded = message.encode("utf-8")
decoded = encoded.decode("utf-8")

assert decoded == message
print(len(message))   # number of Unicode code points
print(len(encoded))   # number of UTF-8 bytes

try:
    encoded.decode("ascii")
except UnicodeDecodeError:
    print("Cannot decode these UTF-8 bytes as ASCII")
~~~

Writing UTF-8 and reading with another encoding can raise `UnicodeDecodeError` or produce **mojibake** (garbled text). On invalid bytes, some decoders allow replacing invalid sequences with **U+FFFD**; that keeps display running but **loses original data**. For critical data, specify strict decoding error handling rather than silently substituting characters.

When working with Python text files, pass `encoding="utf-8"` explicitly to `open()`. Across APIs, HTTP, and databases, align encodings among sender, storage, and receiver. When comparing strings for user identifiers, establish a stable normalization policy early; for **passwords and authentication secrets**, changing normalization rules can affect verification and must be designed explicitly and consistently.

## 6. Same Application, Three Representation Bug Classes

Imagine an application receiving orders via an API, persisting them to a database, and sending network notifications. Three classes of bugs can arise simultaneously:

| Data | Potential Bug | Example | Prevention |
|---|---|---|---|
| Quantity or counter | Domain overflow | Quantity 255 incremented by 1 stored as 0 under `uint8` wraparound | Choose sufficient range; validate bounds; define overflow behavior |
| Prices / totals | Binary float rounding error | 0.1 + 0.2 differs from 0.3 under exact comparison | Use integer minor units or `Decimal` with explicit rounding rules |
| Customer names, keywords | Different bytes and Unicode representations | `café` and `cafe` + U+0301 compare unequal directly | Consistent UTF-8 encoding; normalize per storage/search policy |

These three issues have **different root causes**. Integer overflow exceeds a bounded value domain; floating-point error stems from finite representation and arithmetic precision limits; Unicode discrepancies arise from differences among **text meaning, code points, and bytes**. Thus no single "rounding" or "re-encoding" operation fixes all three.

A data design can specify:

~~~text
order_quantity: integer, 0 <= value <= 1_000_000
unit_price_minor: integer, price in defined minor currency units
customer_name: Unicode string, transferred via UTF-8, NFC-normalized
~~~

This is a **data contract**, not just variable types. Contracts must be validated at system boundaries, especially for data arriving from forms, APIs, imported files, or legacy records.

## 7. Organizing a Reproducible Lab Session

For each phenomenon, follow this sequence:

1. **Formulate a hypothesis:** write the mathematical or business expectation alongside the assumed data type and range.
2. **Prepare boundary inputs:** select values just below, equal to, and just above limits; for text, include both precomposed and decomposed forms.
3. **Observe three things separately:** source value, stored representation (bits or bytes), and value after reading/computing.
4. **Explain discrepancies:** is it wraparound, binary64 rounding, or string decoding/normalization?
5. **Propose a policy:** reject, widen types, compare with tolerance, use integers for money, normalize to NFC, or enforce explicit encodings.
6. **Retest:** the same edge cases must now obey the new contract without breaking normal cases.

Manual lab log template:

| Input | Initial Assumption | Type / Representation | Observed Result | Explanation & Fix |
|---|---|---|---|---|
| 255 + 1 | 256 | `uint8` wraparound | 0 | Exceeded 255; add bounds checking if wraparound is disallowed |
| 0.1 + 0.2 | Exact 0.3 | binary64 | 0.30000000000000004 | Approximate float; choose Decimal if exact decimal is required |
| `"café"` and `"cafe\u0301"` | Equal strings | Unnormalized code points | Unequal | Normalize to NFC before comparing if policy allows |

**Distinguish mathematical results from computer results:** an observation differing from exact math is not necessarily a language "bug". However, if software fails to handle that phenomenon per business requirements, **it is a design bug or wrong data-type choice**.

## 8. Self-Practice Exercises

### Exercise 1 — Exceeding Integer Bounds

Suppose a register keeps the **low 8 bits** of a result and interprets them as both unsigned and two's complement signed. Fill in values for: (a) 254 + 3, (b) 120 + 10, (c) 0 − 2. For (b), if business rules disallow negative numbers, what must be done to prevent wrong results?

### Exercise 2 — Range Validation Conditions

A quantity field ranges from 0 to 255. Write pseudocode for `safe_add(quantity, extra)` returning the sum when both inputs are valid and the sum does not exceed 255; otherwise raise an error. Why is checking the sum only after writing into a wrapping `uint8` field insufficient?

### Exercise 3 — Predicting Floating-Point Results

Predict the results or properties of these Python expressions:

~~~python
0.1 + 0.2 == 0.3
math.isclose(0.1 + 0.2, 0.3, rel_tol=1e-9, abs_tol=1e-12)
(1e16 + 1.0) - 1e16
Decimal("0.1") + Decimal("0.2")
~~~

Assume `import math` and `from decimal import Decimal`. Propose an exact representation for monetary amounts with up to two decimal places.

### Exercise 4 — Vietnamese String Lengths

Consider the Python strings:

~~~python
a = "A"
b = "ế"
c = "é"
d = "e\u0301"
e = "🙂"
~~~

Fill in `len(text)` and `len(text.encode("utf-8"))` for each string. Explain why `c` and `d` can look identical yet compare unequal prior to normalization.

### Exercise 5 — Finding Bugs at System Boundaries

An application receives UTF-8 strings over the network, converts them to Python strings, and stores them in a database. A user types `"café"` on device A and a decomposed equivalent on device B. Direct string equality search gives different results. State a **consistent normalization rule** on input and lookup, and explain why simply "reading UTF-8" does not resolve code-point differences.

### Exercise 6 — Designing Test Cases

Create three test groups, at least three cases each: (i) integers around 8-bit boundaries; (ii) floats near 0 and near very large values; (iii) Vietnamese names / emoji with precomposed, decomposed, and multi-byte sequences. Each case must state inputs, expected result, and test condition.

## 9. Answers and Explanations

**Exercise 1:**

| Operation | Mathematical Value | Low 8 Bits (Unsigned) | 8-Bit Two's Complement |
|---|---:|---:|---:|
| 254 + 3 | 257 | 1 | 1 |
| 120 + 10 | 130 | 130 | −126 |
| 0 − 2 | −2 | 254 | −2 |

To avoid unexpected negatives in (b), choose a representation domain matching business requirements, **check the sum before narrowing to 8-bit signed**, or compute in a wider type and reject out-of-range results.

**Exercise 2:** Verify `0 <= quantity <= 255`, `0 <= extra <= 255`, sum in a wider type, and reject if `quantity + extra > 255`. Once an overflowing result is stored in `uint8` (e.g., 255 + 1 becomes 0), checking `0 <= result <= 255` afterward still passes as "valid" and misses the overflow.

**Exercise 3:** Results are `False`, `True`, `0.0`, and `Decimal('0.3')`. Store money using **integer minor units** (e.g., 12.34 major units stored as 1234 minor units when currency rules permit) or `Decimal` created from strings with explicit rounding policies.

**Exercise 4:**

| String | `len` (code points) | UTF-8 byte count |
|---|---:|---:|
| `"A"` | 1 | 1 |
| `"ế"` | 1 | 3 |
| `"é"` | 1 | 2 |
| `"e\u0301"` | 2 | 3 |
| `"🙂"` | 1 | 4 |

`"é"` is one precomposed code point; `"e\u0301"` has two code points. `unicodedata.normalize("NFC", text)` maps both to the same canonical representation before comparison.

**Exercise 5:** On input, decode bytes as UTF-8, then normalize with NFC per the chosen policy before storing and indexing. On query, apply **the exact same normalization rule** to search inputs. UTF-8 specifies how code points map to bytes; it does not collapse canonically equivalent code-point sequences.

**Exercise 6:** A minimal test suite can include `127 + 0`, `127 + 1`, `255 + 1`; `0.1 + 0.2`, `1e16 + 1.0`, `math.isclose(0.0, 1e-13, abs_tol=1e-12)`; and `"é"`, `"e\u0301"`, `"🙂"`. For each case, record **data type, measurement, comparison rule**, and why the outcome is accepted. For `math.isclose`, the example above returns `True` because the difference `1e-13` is smaller than `abs_tol=1e-12`.

## 10. Self-Check Table for Handling Program Data

| Question | Check to Perform |
|---|---|
| What are the max/min integer values? | Document each field's domain; verify exact types and bit widths |
| How is overflow handled? | Specify error, wraparound, saturation, or wider type |
| Is this a count, currency, or approximation? | Pick `int`, integer minor units, `Decimal`, or `float` accordingly |
| Are two `float`s compared with `==`? | For approximate quantities, define acceptable relative/absolute tolerance |
| Can results be NaN or infinity? | Check `math.isfinite` if the contract disallows special values |
| What does string length mean? | Distinguish bytes, code points, code units, and grapheme clusters |
| What encoding transfers/stores text? | Specify UTF-8 and explicit decoding error policies |
| Are Unicode equivalents compared consistently? | Define a normalization policy and apply it identically at input and query boundaries |
| Have boundary cases been tested? | Near integer limits, very large/small floats, combining marks, and emoji |
| Tested across file/API/DB boundaries? | Verify meaning, value, and text survive a write–read round trip |

**Core takeaway:** computers operate on **finite representations**, not directly on the idealized numbers and strings of mathematics or natural language. When you know how many bits store a value, how floats round, and how text maps to bytes, you can **predict failure modes, write boundary-tight tests, and choose the right handling before bugs reach production**.
