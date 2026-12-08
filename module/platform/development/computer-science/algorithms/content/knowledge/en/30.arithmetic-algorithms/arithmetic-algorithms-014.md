# Representing and Processing Integers Beyond Machine Word Width

A **fixed-width** integer type (such as Java's 32-bit `int` or 64-bit `long`) can only represent values in a finite range. Meanwhile, arithmetic problems often require adding thousand-digit integers, multiplying values far beyond `Long.MAX_VALUE`, computing exact powers, or handling long numeric identifiers **without losing a single digit**.

That is why we need **arbitrary-precision integers**, commonly called **big integers**. Instead of squeezing the whole number into one machine word, we store it as **multiple digits or chunks (limbs)**, performing arithmetic via carry on addition, borrow on subtraction, and pairwise limb products on multiplication.

This lesson belongs to **Number-Theoretic Algorithms**, focusing on:

- When integers exceed `int/long` bounds and why overflow is dangerous.
- **Sign + magnitude** representation using base-`10^9` limbs in **little-endian** order.
- Normalizing zero, stripping leading zeros, and parsing/formatting decimal strings.
- Magnitude comparison, addition with carry, subtraction with borrow, and signed add/subtract.
- **Schoolbook `O(nm)`** multiplication and long division by a small positive integer.
- Division/remainder signs for negatives, modulo, base conversion, and signed bytes.
- Using **`java.math.BigInteger`** in Java 17+, distinguishing it from `BigDecimal`, `double`, and `long`.
- Correctness proofs, complexity analysis, edge cases, a standalone program, and testing strategies.

**Key message:** arbitrary precision does not mean infinite resources. Multi-limb integers still consume RAM, CPU time, and algorithmic overhead proportional to the number of limbs.

## 1. Limits of Fixed-Width Integers

In Java:

| Type | Bits | Minimum value | Maximum value |
| --- | ---: | ---: | ---: |
| `byte` | 8 | `−128` | `127` |
| `short` | 16 | `−32768` | `32767` |
| `int` | 32 | `−2147483648` | `2147483647` |
| `long` | 64 | `−9223372036854775808` | `9223372036854775807` |

These are **signed integers** in two's complement. The `long` range is asymmetric: its most negative value has magnitude one larger than its maximum positive value.

For example, the number:

**`9223372036854775808 = Long.MAX_VALUE + 1`**

cannot be represented as a `long`.

With ordinary `long` addition:

~~~java
long x = Long.MAX_VALUE;
long y = x + 1L;
~~~

`y` silently **wraps around** to `Long.MIN_VALUE` without throwing an error. Multiplication can wrap the same way.

### What Does `BigInteger` Fix?

Java **`BigInteger`** stores magnitude across multiple machine words alongside a sign, allowing numbers billions of times larger than `long`, bounded by available memory/resources.

~~~java
BigInteger x = new BigInteger("9223372036854775807");
BigInteger y = x.add(BigInteger.ONE);
System.out.println(y); // 9223372036854775808
~~~

### `BigInteger` Does Not Automatically Make `long` Safe

If an operation already ran **in `long` and overflowed before conversion**, `BigInteger` receives an **already corrupted** `long`.

Wrong:

~~~java
long a = Long.MAX_VALUE;
BigInteger wrong = BigInteger.valueOf(a + 1);
~~~

Right:

~~~java
BigInteger correct =
        BigInteger.valueOf(Long.MAX_VALUE)
                  .add(BigInteger.ONE);
~~~

To stay exact, **convert to `BigInteger` before performing any operation** that could exceed machine bounds.

## 2. Precision Loss vs. Overflow

Wrong integer values arise from several distinct causes:

1. **Integer overflow**: exceeding `int/long` bounds during addition, multiplication, or bit shifts.
2. **Floating-point precision loss**: `double` cannot represent every large integer exactly.
3. **Parsing errors**: passing large values to `Long.parseLong` throws `NumberFormatException`.
4. **JSON / JavaScript `Number` transport**: multi-digit integers get rounded silently in intermediate layers.
5. **Stripping leading zeros**: valid for numeric values, wrong for formatted identifiers.

### Precision Limits of `double` and JavaScript `Number`

`double` has 53 bits of significand precision. It represents **every integer from `−(2^53)` to `2^53`** exactly, yet loses integers outside that interval.

For example:

**`9007199254740993 = 2^53+1`**

cannot be stored accurately as a standard JavaScript `Number`.

For mathematical integers, JavaScript uses **`BigInt`** or passes values as **decimal strings** handled by a big-integer library. Never let an intermediate pipeline convert large integers to `double` and expect exact digits back.

### Numeric Values vs. Identifiers

Numerically, `"000123"` and `"123"` both equal `123`. Yet an account number or transaction ID may require preserving `"000123"`.

**`BigInteger` stores numeric value, not original formatting.** If leading zeros or a leading `+` sign matter, keep a separate **`String`**.

## 3. Sign–Magnitude Representation Model

We need two components:

- **`sign`**: `−1` for negative, `0` for zero, `+1` for positive.
- **`magnitude`**: a sequence of nonnegative chunks representing the absolute value.

Choose an internal base:

**`BASE = 10^9 = 1_000_000_000`**.

Each chunk (limb) lies in **`0` to `BASE−1`**.

Using a **little-endian** array means **the least significant limb sits at index `0`**:

**`|x| = limb[0] + limb[1]·BASE + limb[2]·BASE² + ...`**.

Example:

~~~text
x = 1234567890123456789012345678901234567890

Group from right to left (9 digits per group):
1234 | 567890123 | 456789012 | 345678901 | 234567890

little-endian limbs:
[234567890, 345678901, 456789012, 567890123, 1234]
~~~

Zero is represented by:

**`sign=0`**, **`limbs=[]`**.

This is the **unique, canonical** representation of `0` in the program.

### Why Place the Lowest Limb First?

Paper-and-pencil addition, subtraction, and multiplication proceed from ones upward to higher digits. Little-endian order lets us:

- Start at index `0`.
- Propagate carry/borrow to index `i+1`.
- Avoid shifting the entire array when a carry extends the length.
- Update position `i+j` directly in schoolbook multiplication.

When formatting back to decimal, walk from the **highest limb down to the lowest** and zero-pad every limb after the leading one.

## 4. Choosing Base `10`, `10^9`, or `2^32`?

### One Decimal Digit per Element

Storing `0..9` per element (e.g., `12345` as `[5,4,3,2,1]`) is easy to trace by hand, yet requires many array elements and loop iterations.

### Base-`10^9` Limbs

Each `int` packs up to nine decimal digits, cutting array length roughly 9× compared to single digits.

For two limbs `<10^9`, their product is `<10^18`, fitting comfortably inside **signed `long`**. This gives an overflow-safe zone for multiplying two limbs once cast to `long`.

In code:

~~~java
long product = (long) a[i] * b[j];
~~~

Crucially, you must **cast to `long` before multiplying**. Writing `a[i]*b[j]` with two `int`s multiplies in `int` and overflows before widening to `long`.

### Base `2^32` or `2^64`

High-performance `BigInteger` libraries use power-of-2 word bases for fast bit shifts, word multiplication, and byte serialization.

However, handling unsigned words in signed primitive types requires careful masking, shifts, and carry logic; base `2^32` lacks the simple signed-`long` product margin for accumulated terms.

This lesson picks **`10^9`** for clarity and clean decimal conversion, without claiming it is the fastest base for every library.

## 5. Representation Invariants and Normalization

A valid `BigDec` satisfies:

1. Every limb lies in **`[0,BASE−1]`**.
2. No trailing zero limb (highest-order limb is nonzero) when magnitude is non-empty.
3. If magnitude is empty, `sign=0`.
4. If magnitude is non-empty, `sign` is only `−1` or `+1`.
5. No duplicate representations for zero (such as `+0`, `−0`, `[0,0]`).

### Trimming Leading High-Order Zeros

After subtraction or multiplication, the array may have zero limbs at the high end. For instance, `[5,0,0]` still represents `5`.

Shrink the effective length:

~~~java
int used = digits.length;
while (used > 0 && digits[used - 1] == 0) {
    used--;
}
digits = Arrays.copyOf(digits, used);
~~~

If `used=0`, `sign` must become `0`.

### Why Normalization Helps

- Magnitude comparison can start immediately from **limb count**.
- String output never emits spurious leading zeros.
- Zero checks are trivial.
- Subtracting two equal numbers yields canonical zero.
- Operations never need special cases for `-0`.

Normalization is a **data-type invariant**, not merely output formatting.

## 6. Parsing Very Long Decimal Strings

Given string `s`, we must parse it **without passing the entire string to `Long.parseLong`**.

Procedure:

1. Verify `s` is non-null and non-empty.
2. Read an optional leading `'-'` or `'+'`.
3. Verify all remaining characters are ASCII digits `'0'..'9'`.
4. Skip leading `'0'` digits semantically.
5. If no digits remain, return canonical zero.
6. Working right to left, slice chunks of at most **9 digits**.
7. Parse each small chunk safely with `Integer.parseInt` (always `<10^9`).
8. Place chunks into the little-endian limb array.

Example:

~~~text
input = -0001234567890123

Strip sign and leading zeros:
1234567890123

9-digit groups from right:
1234 | 567890123

sign  = -1
limbs = [567890123, 1234]
~~~

### Do Not Silently Trim Whitespace Unless Specified

The program rejects strings with spaces, commas, underscores, or letters. This is a strict **pure decimal string** parsing contract.

If inputs include thousands separators or locale formatting, strip them in a separate preprocessing layer rather than quietly accepting arbitrary characters.

### Parse Complexity

For `D` decimal digits, each character is checked once and each `≤9`-digit chunk is parsed once:

**`O(D)` time**, producing **`O(D/9)` limbs**.

## 7. Converting a Limb Array to a String

To format the number:

1. If `sign=0`, return **`"0"`**.
2. If `sign<0`, append `'-'`.
3. Print the highest limb as a regular decimal integer with no leading zeros.
4. For each remaining limb in descending order, print **exactly 9 digits**, padding with leading `'0'`s as needed.

Example:

~~~text
limbs = [5, 3, 12]
BASE  = 10^9

Highest limb: "12"
Next limb:    "000000003"
Lowest limb:  "000000005"

Output:
12000000003000000005
~~~

Without 9-digit zero-padding, the same array would print the wrong magnitude. For example, limbs `[5,3]` represent:

**`3·10^9+5=3000000005`**, not `"35"`.

Formatting runs in **`O(D)`** time in the number of output digits.

## 8. Comparing Magnitudes and Signed Integers

Assume two magnitudes `A` and `B` are normalized.

To compare `|A|` and `|B|`:

1. If limb counts differ, the number with **more limbs** has greater magnitude.
2. If limb counts match, compare from the **highest limb** downward.
3. At the first differing limb, the larger limb wins.
4. If all limbs match, the magnitudes are equal.

For signed numbers:

- Negatives are always smaller than `0` and positives.
- `0` is smaller than positives and larger than negatives.
- Two positives: use `compareMagnitude`.
- Two negatives: **invert** the result of `compareMagnitude`.

Examples:

~~~text
Compare(+123, +45) -> +1
Compare(-123, -45) -> -1
Compare(-0, 0)    ->  0  (canonical zero)
~~~

Comparison runs in **`O(max(L_A,L_B))`** worst-case time, where `L` is limb count.

### `equals` and `hashCode`

When building an immutable numeric type used as keys in `HashMap/HashSet`, implement **`equals()` and `hashCode()`** based on normalized `sign` and `limbs`. Never use **`==`** to compare the values of two Java objects.

In the Java code, the limb array is copied on construction, fields are `final`, and no external mutation is exposed; hence the type is **immutable**.

## 9. Adding Magnitudes: Per-Limb Carry

Given two nonnegative magnitudes `A,B` with little-endian limbs:

At position `i`, compute:

**`sum = a[i] + b[i] + carry`**,

treating out-of-bounds limbs as `0`.

Then:

**`result[i] = sum mod BASE`**.

**`carry = floor(sum/BASE)`**.

Finally, if `carry>0`, append a new limb.

### Example

Using `BASE=100` for readability (instead of `BASE=10^9` in code):

~~~text
A = 9999  -> limbs [99,99]
B = 1     -> limbs [1]

i=0: 99+1 = 100 -> digit 0, carry 1
i=1: 99+0+1 =100 -> digit 0, carry 1
End: carry 1

result limbs [0,0,1]
result = 10000
~~~

### Intermediate Bounds

Since every limb is `≤BASE−1` and `carry≤1`:

**`sum≤2·BASE−1`**.

With `BASE=10^9`, `sum<2·10^9`, fitting easily in `long` (and `int`); the demo uses `long` for consistency and to avoid `int` arithmetic pitfalls.

Addition complexity: **`O(max(L_A,L_B))`**.

## 10. Subtracting Magnitudes: Per-Limb Borrow

Assume **`A≥B≥0`** has already been established.

At position `i`:

**`difference = a[i] − b[i] − borrow`**.

If `difference<0`:

- Add `BASE` to `difference`.
- Set `borrow=1`.

If `difference≥0`:

- `borrow=0`.

Store `difference` in `result[i]`.

### Example

With `BASE=100`:

~~~text
A = 10000 -> limbs [0,0,1]
B = 1     -> limbs [1]

i=0: 0-1 = -1 -> 99, borrow 1
i=1: 0-0-1 = -1 -> 99, borrow 1
i=2: 1-0-1 =  0 -> 0, borrow 0

result [99,99,0], trim -> [99,99]
result = 9999
~~~

Magnitude subtraction must only be called when **`A≥B`**. Calling it reversed leaves a nonzero final borrow and garbage output. For signed numbers, always compare magnitudes first to pick the subtraction direction.

Subtraction complexity: **`O(L_A)`** when `A≥B`.

## 11. Signed Addition and Subtraction

Let `A=s_A·|A|` and `B=s_B·|B|`.

### Addition

- If `A=0`, return `B`.
- If `B=0`, return `A`.
- If signs match, **add magnitudes** and keep the common sign.
- If signs differ, **subtract the smaller magnitude from the larger** and take the sign of the larger magnitude.
- If magnitudes are equal and signs differ, return canonical zero.

Examples:

~~~text
(+700) + (+80) = +780
(-700) + (-80) = -780
(+700) + (-80) = +620
(-700) + (+80) = -620
(+700) + (-700) = 0
~~~

### Subtraction

**`A−B=A+(-B)`**.

Implement `negate()` flipping the sign (except zero), then reuse the proven `add` logic.

### Cases to Test

- `A+B` with huge `A,B`.
- `A+(-A)=0`, never producing `-0`.
- `A−A=0`.
- `A−B` when `B>A`.
- `A+B` when `A` is negative, `B` is positive, and `|A|<|B|`.
- `A+B` when `A` is negative, `B` is positive, and `|A|>|B|`.

Never implement signed add/subtract by operating solely on limb arrays while ignoring signs.

## 12. Schoolbook Multiplication on Limbs

With:

**`A=Σ a[i]·BASE^i`**, **`B=Σ b[j]·BASE^j`**,

we have:

**`A·B=ΣᵢΣⱼ a[i]·b[j]·BASE^(i+j)`**.

Thus the product of limbs `i` and `j` contributes to position **`i+j`** in the output array.

Procedure:

1. Allocate `result` of **`L_A+L_B`** zeroed limbs.
2. For each `a[i]`, multiply by each `b[j]`.
3. At `i+j`, sum that product, the existing `result[i+j]`, and `carry`.
4. Store **`cur mod BASE`** into `result[i+j]`, `carry=cur/BASE`.
5. After the `j` loop, propagate `carry` into `i+L_B` (continuing if needed).
6. Trim high zeros and attach sign `s_A·s_B`.

### Safety Bound in `long`

Inside the inner loop:

- `0≤result[i+j]≤BASE−1`.
- `0≤a[i],b[j]≤BASE−1`.
- `0≤carry≤BASE−1`.

Hence:

**`cur≤(BASE−1)²+(BASE−1)+(BASE−1)=BASE²−1`**.

With `BASE=10^9`:

**`cur≤10^18−1 < Long.MAX_VALUE`**.

Thus `long` multiplication and accumulation remain safe under these exact bounds. Raising `BASE` to `10^10` in signed `long` would invalidate this proof.

### Negative Multiplication Examples

~~~text
(-123) * 45 = -5535
(-123) * (-45) = 5535
0 * 12345678901234567890 = 0
~~~

The sign is applied **after multiplying magnitudes**. Individual limbs are never negative.

### Complexity

If `A` has `L_A` limbs and `B` has `L_B` limbs, schoolbook multiplication performs:

**`O(L_A·L_B)`** limb multiplications.

For two `L`-limb numbers: **`O(L²)`**.

High-performance big-integer libraries switch to Karatsuba, Toom–Cook, or FFT/NTT for large sizes, whereas **schoolbook** is simple, easy to verify, and great for learning the fundamentals.

## 13. Long Division by a Small Positive Integer

Dividing **a big integer by a small positive integer** is essential for computing quotients, remainders, and base conversions.

Given dividend `A` with little-endian limbs and positive `int` divisor `d>0`, iterate **from highest limb down to lowest**, carrying remainder `rem`:

**`cur = rem·BASE + a[i]`**.

Then:

**`quotient[i] = floor(cur/d)`**.

**`rem = cur mod d`**.

Invariant: after processing the high-limb prefix, the prefix value equals:

**`d·prefixQuotient + rem`**, with `0≤rem<d`.

### Why Does `cur` Fit in `long`?

For positive `int` `d`:

**`0≤rem<d≤2^31−1`** and **`a[i]<BASE`**.

Therefore:

**`cur<d·BASE≤(2^31−1)·10^9 < Long.MAX_VALUE`**.

`long` arithmetic is completely safe for `BASE=10^9`.

### Why Is Each Quotient Limb `< BASE`?

From `cur<d·BASE`, it follows that:

**`floor(cur/d)<BASE`**.

So `quotient[i]` is always a valid limb.

### Sign Rules for Quotient and Remainder

This lesson uses **truncation-toward-zero division**, matching Java's `BigInteger.divideAndRemainder` for positive divisors:

- `quotient` takes the dividend's sign (if nonzero).
- `remainder` takes the dividend's sign (if nonzero).
- **`A=d·quotient+remainder`**.
- **`|remainder|<d`**.

Example:

~~~text
-100 / 7 -> quotient = -14, remainder = -2
-100 = 7*(-14) + (-2)
~~~

This is **not** canonical nonnegative modulo. Modulo `d>0`, the canonical remainder of `-100` is `5`, whereas truncation remainder is `-2`.

If **nonnegative `mod`** is required, normalize the remainder using the standard modulo rule.

## 14. Multi-Digit Worked Example Comparison

Let:

~~~text
A = 1234567890123456789012345678901234567890
B = 987654321098765432109876543210
~~~

Both far exceed `long`.

Results:

~~~text
A+B =
1234567891111111110111111111011111111100

A-B =
1234567889135802467913580246791358024680

B-A =
-1234567889135802467913580246791358024680

A*B =
1219326311370217952261850327337448559633622923332237463801111263526900

A/97 quotient =
12727504021891307103220058545373552246

A/97 remainder =
28
~~~

Testing negative division:

~~~text
(-A)/97 quotient =
-12727504021891307103220058545373552246

(-A)/97 remainder =
-28
~~~

Independent verification:

**`A = 97·quotient + 28`**.

For `-A`:

**`-A = 97·(−quotient) − 28`**.

### Why Is This Example Helpful?

These outputs exercise:

- Multi-limb carry propagation in addition.
- Multi-limb borrow in subtraction.
- Multiplication of operands of different lengths.
- Signed quotient and remainder following Java semantics.
- Digit counts far beyond `int`, `long`, and exact `double`.

Use **`BigInteger`** as an independent oracle for custom limb arrays rather than testing limb code only against itself.

## 15. `BigInteger` in Java 17+

**`java.math.BigInteger`** provides arbitrary-precision integers and well-optimized arithmetic. Most real Java applications should use the standard library rather than rolling custom big integers, unless implementing the internals is the task itself or a language lacks them.

### Constructing from Strings and Primitives

~~~java
BigInteger a =
        new BigInteger("123456789012345678901234567890");
BigInteger b = BigInteger.valueOf(97L);
~~~

Do not route through `Long.parseLong`. When a string exceeds `long`, **`new BigInteger(String)`** parses it directly.

Common methods:

| Method | Meaning |
| --- | --- |
| `add(b)` | Addition |
| `subtract(b)` | Subtraction |
| `multiply(b)` | Multiplication |
| `divide(b)` | Quotient truncated toward `0` |
| `remainder(b)` | Signed remainder |
| `divideAndRemainder(b)` | Both quotient and remainder |
| `mod(m)` | Nonnegative remainder, requires `m>0` |
| `gcd(b)` | Nonnegative greatest common divisor |
| `pow(int n)` | Exact power, nonnegative `int` `n` |
| `modPow(e,m)` | Modular exponentiation |
| `modInverse(m)` | Modular inverse when it exists |
| `shiftLeft(k), shiftRight(k)` | Bit shifts in `BigInteger` semantics |
| `bitLength()` | Bit length of minimal representation per API contract |
| `toString(radix)` | Format in base `2..36` |
| `compareTo(b), equals(b)` | Value ordering or equality |

### `BigInteger` Is Immutable

`BigInteger` is **immutable**:

~~~java
BigInteger x = BigInteger.TEN;
x.add(BigInteger.ONE);      // x is still 10.
x = x.add(BigInteger.ONE);  // x becomes 11.
~~~

Methods return **new objects** without mutating the receiver.

**Never use `==` to compare `BigInteger` values.** Use `equals` or `compareTo`:

~~~java
if (x.equals(y)) { /* equal values */ }
if (x.compareTo(y) > 0) { /* x greater */ }
~~~

### Common API Traps

- `BigInteger.pow` takes an **`int` exponent**, not an arbitrary `BigInteger`.
- `BigInteger.modPow` takes `BigInteger` exponent and modulus subject to API preconditions.
- `BigInteger.intValue()` and `longValue()` silently **drop high bits** if the value does not fit.
- Use **`intValueExact()`** or **`longValueExact()`** to throw on truncation.

## 16. Distinguishing `BigInteger` and `BigDecimal`

**`BigInteger`** represents **integers** with no fractional part.

**`BigDecimal`** represents exact decimal numbers via an **unscaled value** and **scale**, ideal when preserving exact decimal places (such as currency).

Examples:

~~~text
BigInteger("10000000000000000000")
-> Integer 10^19.

BigDecimal("123.4500")
-> Decimal value with scale=4.
~~~

Do not use `BigInteger` for fractional currency amounts unless explicitly storing **smallest integer units** (e.g., cents) and managing scale externally.

Never pass `double` to `BigDecimal` if preserving an exact decimal literal is the goal. Use:

~~~java
new BigDecimal("0.1")
~~~

instead of trying to recover an exact decimal from a rounded floating-point value.

### Non-Fractional Division in `BigInteger`

**`BigInteger.divide()`** performs integer division, not fractional division. If exact rational values like `1/3` are required, store a reduced **`BigInteger` numerator/denominator** pair.

If bounded-precision decimals are needed, use `BigDecimal.divide` with an explicit scale and `RoundingMode`, never assuming every quotient has a finite decimal expansion.

## 17. Bases 2, 16, 36 and String Conversions

An integer is an abstract **value** with many string representations:

~~~text
Decimal: 255
Binary : 11111111
Hex    : ff
~~~

`BigInteger` supports:

~~~java
BigInteger x = new BigInteger("FF", 16); // 255
String binary = x.toString(2);          // "11111111"
String hex = x.toString(16);            // "ff"
~~~

The `BigDec` class in this lesson accepts only decimal strings to keep focus on base-`10^9` limbs. To parse hex or binary manually, accumulate digit by digit:

**`value = value·radix + digit`**.

To format in any `radix`, repeatedly divide by `radix` and collect remainders in reverse.

### Decimal Digits and Bit Length

An integer with `D` decimal digits typically requires roughly:

**`D·log₂(10) ≈ 3.322D` bits**.

For instance, `A` has `40` decimal digits and exact `bitLength` **`130`**.

`2^128` has **`129` bits** in its positive representation: one `1` bit at index `128` followed by `128` zero bits.

### Endianness

In `BigDec`, little-endian refers to **limb order in the Java array**, not CPU endianness or network byte order.

When serializing to bytes, explicitly specify **byte order**, sign encoding, width, and padding. Never mix internal limb arrays into wire protocols without a formal specification.

## 18. Bytes, Sign, and Two's Complement Representation

Java `BigInteger` reads and emits bytes per its API contract:

**`toByteArray()` returns a big-endian, two's-complement representation** of minimal length.

This has two consequences:

1. A positive number whose top bit of the first byte is `1` gets **a leading `0` byte** so it is not read as negative.
2. Negative numbers use two's complement, not a separate sign byte plus unsigned magnitude bytes.

To parse a `byte[]` as a **positive unsigned magnitude**, Java provides:

~~~java
BigInteger positive = new BigInteger(1, bytes);
~~~

Whereas:

~~~java
BigInteger signed = new BigInteger(bytes);
~~~

interprets the bytes as signed two's complement.

### Why This Matters

A hash, binary ID, public key, or network field is often an unsigned `byte[]`. Passing those bytes directly to `new BigInteger(bytes)` can silently turn them into **negative** integers.

When fixed byte counts or leading zero bytes matter, **`BigInteger.toByteArray()` does not preserve the original byte count**. Fixed-width encoding requires explicit zero-padding or checked stripping of leading sign bytes.

### Note on Cryptography

`BigInteger` is an arithmetic building block, not a guarantee that algorithms built on it are cryptographically secure. Digital signatures, encryption, and key handling require vetted cryptographic algorithms/libraries, secure RNGs, and side-channel protections.

Never roll custom cryptography with `BigInteger` arithmetic and assume it is secure simply because the numbers are huge.

## 19. Complete Java 17+: Custom Representation vs. `BigInteger`

The program below defines **`BigDec`** as a signed integer type whose magnitude is stored in **`int[] limbs` (little-endian, `BASE=10^9`)**.

It implements:

- **`parse`** and **`toString`** for long decimal strings, `+/-` signs, and leading zeros.
- **`compareTo`**, **`equals`**, **`hashCode`**, **`negate`**.
- **`add`** and **`subtract`**, handling signs, carries, and borrows.
- **`multiply`** via `O(nm)` schoolbook multiplication.
- **`divideByPositiveInt`** returning quotient and signed remainder (truncated toward `0`).
- Long-input examples, `-0` normalization, negative addition/multiplication.
- `BigInteger` showcases: addition beyond `long`, `2^100`, `modPow`, `gcd`, `remainder/mod`, `bitLength`, radix conversion, and byte-sign round-trip.

**File:** `HugeIntegerRepresentationDemo.java`

~~~java
import java.math.BigInteger;
import java.util.Arrays;
import java.util.Objects;

public class HugeIntegerRepresentationDemo {

    static final int BASE = 1_000_000_000;

    record DivRem(BigDec quotient, long remainder) {}

    static final class BigDec implements Comparable<BigDec> {
        static final BigDec ZERO =
                new BigDec(0, new int[0]);

        final int sign;   // -1, 0 or +1
        final int[] limbs; // least significant limb first

        private BigDec(int requestedSign, int[] values) {
            int length = values.length;
            while (length > 0 && values[length - 1] == 0) {
                length--;
            }

            limbs = Arrays.copyOf(values, length);
            sign = length == 0 ? 0 :
                    (requestedSign < 0 ? -1 : 1);
        }

        static BigDec parse(String s) {
            Objects.requireNonNull(s, "number");

            if (s.isEmpty()) {
                throw new NumberFormatException("Empty number");
            }

            int sign = 1;
            int pos = 0;

            if (s.charAt(0) == '-' || s.charAt(0) == '+') {
                if (s.charAt(0) == '-') sign = -1;
                pos = 1;
            }

            if (pos == s.length()) {
                throw new NumberFormatException("Missing digits");
            }

            for (int i = pos; i < s.length(); i++) {
                char c = s.charAt(i);
                if (c < '0' || c > '9') {
                    throw new NumberFormatException(
                            "Only ASCII decimal digits");
                }
            }

            while (pos < s.length()
                    && s.charAt(pos) == '0') {
                pos++;
            }
            if (pos == s.length()) return ZERO;

            int count = (s.length() - pos + 8) / 9;
            int[] digits = new int[count];

            int index = 0;
            for (int end = s.length(); end > pos; end -= 9) {
                int from = Math.max(pos, end - 9);
                digits[index++] = Integer.parseInt(
                        s.substring(from, end));
            }

            return new BigDec(sign, digits);
        }

        @Override
        public String toString() {
            if (sign == 0) return "0";

            StringBuilder sb = new StringBuilder();
            if (sign < 0) sb.append('-');

            sb.append(limbs[limbs.length - 1]);

            for (int i = limbs.length - 2; i >= 0; i--) {
                String chunk = Integer.toString(limbs[i]);
                for (int j = chunk.length(); j < 9; j++) {
                    sb.append('0');
                }
                sb.append(chunk);
            }

            return sb.toString();
        }

        private static int compareAbs(int[] a, int[] b) {
            if (a.length != b.length) {
                return Integer.compare(a.length, b.length);
            }

            for (int i = a.length - 1; i >= 0; i--) {
                if (a[i] != b[i]) {
                    return Integer.compare(a[i], b[i]);
                }
            }

            return 0;
        }

        @Override
        public int compareTo(BigDec other) {
            Objects.requireNonNull(other, "other");

            if (sign != other.sign) {
                return Integer.compare(sign, other.sign);
            }
            if (sign == 0) return 0;

            return sign * compareAbs(limbs, other.limbs);
        }

        @Override
        public boolean equals(Object other) {
            return other instanceof BigDec x
                    && sign == x.sign
                    && Arrays.equals(limbs, x.limbs);
        }

        @Override
        public int hashCode() {
            return 31 * sign + Arrays.hashCode(limbs);
        }

        BigDec negate() {
            if (sign == 0) return this;
            return new BigDec(-sign, limbs);
        }

        private static int[] addAbs(int[] a, int[] b) {
            int length = Math.max(a.length, b.length);
            int[] out = new int[length + 1];

            long carry = 0;
            for (int i = 0; i < length; i++) {
                long x = i < a.length ? a[i] : 0;
                long y = i < b.length ? b[i] : 0;

                long sum = x + y + carry;
                out[i] = (int) (sum % BASE);
                carry = sum / BASE;
            }
            out[length] = (int) carry;
            return out;
        }

        // Requires |a| >= |b|.
        private static int[] subtractAbs(
                int[] a, int[] b) {
            int[] out = new int[a.length];
            long borrow = 0;

            for (int i = 0; i < a.length; i++) {
                long x = a[i];
                long y = i < b.length ? b[i] : 0;

                long diff = x - y - borrow;
                if (diff < 0) {
                    diff += BASE;
                    borrow = 1;
                } else {
                    borrow = 0;
                }
                out[i] = (int) diff;
            }

            return out;
        }

        BigDec add(BigDec other) {
            Objects.requireNonNull(other, "other");

            if (sign == 0) return other;
            if (other.sign == 0) return this;

            if (sign == other.sign) {
                return new BigDec(
                        sign, addAbs(limbs, other.limbs));
            }

            int cmp = compareAbs(limbs, other.limbs);

            if (cmp == 0) return ZERO;

            if (cmp > 0) {
                return new BigDec(
                        sign,
                        subtractAbs(limbs, other.limbs));
            }

            return new BigDec(
                    other.sign,
                    subtractAbs(other.limbs, limbs));
        }

        BigDec subtract(BigDec other) {
            Objects.requireNonNull(other, "other");
            return add(other.negate());
        }

        BigDec multiply(BigDec other) {
            Objects.requireNonNull(other, "other");

            if (sign == 0 || other.sign == 0) {
                return ZERO;
            }

            int[] out =
                    new int[limbs.length + other.limbs.length];

            for (int i = 0; i < limbs.length; i++) {
                long carry = 0;

                for (int j = 0; j < other.limbs.length; j++) {
                    int at = i + j;
                    long cur = (long) out[at]
                            + (long) limbs[i] * other.limbs[j]
                            + carry;

                    out[at] = (int) (cur % BASE);
                    carry = cur / BASE;
                }

                int pos = i + other.limbs.length;
                while (carry != 0) {
                    long cur = (long) out[pos] + carry;
                    out[pos] = (int) (cur % BASE);
                    carry = cur / BASE;
                    pos++;
                }
            }

            return new BigDec(sign * other.sign, out);
        }

        // Division truncates toward zero, as BigInteger does.
        // The divisor is a positive int.
        DivRem divideByPositiveInt(int divisor) {
            if (divisor <= 0) {
                throw new IllegalArgumentException(
                        "Divisor must be positive");
            }

            int[] quotient = new int[limbs.length];
            long rem = 0;

            for (int i = limbs.length - 1; i >= 0; i--) {
                long cur = rem * BASE + limbs[i];
                quotient[i] = (int) (cur / divisor);
                rem = cur % divisor;
            }

            long signedRem = sign < 0 ? -rem : rem;
            return new DivRem(
                    new BigDec(sign, quotient),
                    signedRem);
        }
    }

    static void check(
            BigDec actual, BigInteger expected) {
        if (!new BigInteger(actual.toString())
                .equals(expected)) {
            throw new AssertionError(
                    "BigDec differs from BigInteger");
        }
    }

    public static void main(String[] args) {
        String aText =
                "1234567890123456789012345678901234567890";
        String bText =
                "987654321098765432109876543210";

        BigDec a = BigDec.parse(aText);
        BigDec b = BigDec.parse(bText);

        BigInteger refA = new BigInteger(aText);
        BigInteger refB = new BigInteger(bText);

        check(a.add(b), refA.add(refB));
        check(a.subtract(b), refA.subtract(refB));
        check(a.multiply(b), refA.multiply(refB));

        DivRem d = a.divideByPositiveInt(97);
        BigInteger[] checkDivision = refA.divideAndRemainder(
                BigInteger.valueOf(97));
        check(d.quotient(), checkDivision[0]);
        if (d.remainder() != checkDivision[1].longValueExact()) {
            throw new AssertionError("Wrong remainder");
        }

        System.out.println("a: " + a);
        System.out.println("b: " + b);
        System.out.println("a+b: " + a.add(b));
        System.out.println("a-b: " + a.subtract(b));
        System.out.println("b-a: " + b.subtract(a));
        System.out.println("a*b: " + a.multiply(b));
        System.out.println("a / 97: quotient="
                + d.quotient() + ", remainder=" + d.remainder());

        DivRem neg = a.negate().divideByPositiveInt(97);
        System.out.println("(-a) / 97: quotient="
                + neg.quotient()
                + ", remainder=" + neg.remainder());

        System.out.println("canonical -0000: "
                + BigDec.parse("-000000"));
        System.out.println("leading +00012300456: "
                + BigDec.parse("+00012300456"));
        System.out.println("signed addition: "
                + BigDec.parse("-12345678901234567890")
                        .add(BigDec.parse("987654321")));
        System.out.println("signed product: "
                + BigDec.parse("-12345678901234567890")
                        .multiply(BigDec.parse("987654321")));
        System.out.println("a compare b: "
                + a.compareTo(b));

        BigInteger max = BigInteger.valueOf(Long.MAX_VALUE);
        System.out.println("long max + 1: "
                + max.add(BigInteger.ONE));
        System.out.println("2^100: "
                + BigInteger.TWO.pow(100));
        System.out.println("2^1000 mod 1000000007: "
                + BigInteger.TWO.modPow(
                        BigInteger.valueOf(1000),
                        BigInteger.valueOf(1000000007L)));
        System.out.println("gcd(48,18): "
                + BigInteger.valueOf(48).gcd(
                        BigInteger.valueOf(18)));

        BigInteger negative = BigInteger.valueOf(-14);
        BigInteger five = BigInteger.valueOf(5);
        System.out.println("(-14) remainder 5: "
                + negative.remainder(five));
        System.out.println("(-14) mod 5: "
                + negative.mod(five));

        System.out.println("2^128 bitLength: "
                + BigInteger.ONE.shiftLeft(128).bitLength());

        BigInteger unsigned64 =
                new BigInteger("18446744073709551615");
        System.out.println("uint64 max hex: "
                + unsigned64.toString(16));
        System.out.println("byte sign round-trip: "
                + unsigned64.equals(
                        new BigInteger(unsigned64.toByteArray())));
    }
}
~~~

Run with JDK 17 or later:

~~~bash
javac -encoding UTF-8 HugeIntegerRepresentationDemo.java
java HugeIntegerRepresentationDemo
~~~

**Exact program output:**

~~~text
a: 1234567890123456789012345678901234567890
b: 987654321098765432109876543210
a+b: 1234567891111111110111111111011111111100
a-b: 1234567889135802467913580246791358024680
b-a: -1234567889135802467913580246791358024680
a*b: 1219326311370217952261850327337448559633622923332237463801111263526900
a / 97: quotient=12727504021891307103220058545373552246, remainder=28
(-a) / 97: quotient=-12727504021891307103220058545373552246, remainder=-28
canonical -0000: 0
leading +00012300456: 12300456
signed addition: -12345678900246913569
signed product: -12193263112482853211126352690
a compare b: 1
long max + 1: 9223372036854775808
2^100: 1267650600228229401496703205376
2^1000 mod 1000000007: 688423210
gcd(48,18): 6
(-14) remainder 5: -4
(-14) mod 5: 1
2^128 bitLength: 129
uint64 max hex: ffffffffffffffff
byte sign round-trip: true
~~~

### Important Code Details

**Immutable `BigDec`:** fields are `final`, and the constructor copies the array. Callers cannot mutate the array afterward, so addition and multiplication never alter operands.

**`ZERO`:** there is only one canonical zero in every result; `parse("-000")` returns `ZERO`, and `negate(ZERO)` stays `ZERO`.

**`add/subtract`:** handles signs explicitly; `subtract` delegates to `add` with `negate`, eliminating duplicate logic.

**`multiply`:** each limb multiplication casts to `long` first; intermediate values stay below `BASE²` and inside `long`.

**`divideByPositiveInt`:** scans from highest limb down to lowest using `long` `rem`, returning a signed remainder matching `BigInteger.divideAndRemainder`.

**`toString`:** the highest limb is unpadded, while every lower limb is padded to exactly 9 digits.

**`check`:** compares the three big operations and division against `BigInteger` in `main`. This is a smoke check in the demo, not a replacement for property-based testing across many inputs.

**Object equality:** `BigDec` implements `equals` and `hashCode`, enabling value-based storage in collections without relying on object identity.

### Demo Scope

The program **does not implement dividing a `BigDec` by an arbitrary `BigDec`**. It only divides by **a positive `int`**. When full big-integer division is needed, use `BigInteger` or implement normalized long division.

The program also omits Karatsuba/FFT, binary-packed representations, and general bit operations. It is an inspectable example designed to teach **multi-limb representation and signed arithmetic**.

## 20. Complexity for Multi-Digit Numbers

Let `L_A` and `L_B` be the limb counts of the two numbers, with `BASE=10^9`.

| Operation | Schoolbook time | Output / auxiliary space |
| --- | --- | --- |
| Parse `D` decimal digits | `O(D)` | `O(ceil(D/9))` |
| Format `D` digits | `O(D)` | `O(D)` output characters |
| Comparison | `O(max(L_A,L_B))` worst case | `O(1)` auxiliary |
| Addition | `O(max(L_A,L_B))` | `O(max(L_A,L_B))` |
| Subtraction | `O(L_A)` once `\|A\|≥\|B\|` | `O(L_A)` |
| Multiplication | `O(L_A·L_B)` | `O(L_A+L_B)` |
| Division by positive `int` | `O(L_A)` | `O(L_A)` |
| GCD, dividing two big integers | Algorithm-dependent | Size/implementation-dependent |

### Word Operations vs. Bit Complexity

In the table, each limb addition/multiplication is treated as `O(1)` in safe `long`. This is the **word-RAM** model for fixed-width limbs.

When optimizing algorithms for giant integers, analyze multiplication, division, and memory access costs more finely; never claim `BigInteger` addition or multiplication is `O(1)`.

### Why Does Schoolbook Multiplication Use `O(L_A+L_B)` Space?

The product array has at most `L_A+L_B` limbs (the product of `L_A`-limb and `L_B`-limb numbers never reaches `BASE^(L_A+L_B)`). The loop uses only a few scalar `carry` and `cur` variables.

### Faster Multiplication Algorithms

Karatsuba lowers complexity from `O(L²)` to roughly **`O(L^1.585)`** for balanced large inputs. Toom–Cook and transform-based methods (FFT/NTT or other big-integer multipliers) scale even better at massive sizes.

Crossover thresholds depend on runtime, operand size, memory, and library internals. Do not hardcode assumptions about exact JDK thresholds across versions.

## 21. Big-Integer Division, Euclid, and Large Powers

### Dividing Two Very Large Integers

Dividing `BigDec` by an arbitrary `BigDec` requires:

- Magnitude comparison.
- Quotient digit/limb estimation.
- Subtracting appropriate multiples of the divisor.
- Borrow management, normalization, and sign handling.
- Enforcing **`A=B·Q+R`** and `|R|<|B|`.

General long division is substantially trickier than schoolbook add/subtract/multiply; study sign and normalization rules carefully before implementing it.

Java `BigInteger` supplies battle-tested **`divide`, `remainder`, and `divideAndRemainder`**. Prefer them unless custom implementation is required.

### Euclid on `BigInteger`

Greatest common divisor is computed via:

**`gcd(a,b)=gcd(b,a mod b)`**,

repeating until `b=0`.

Example:

~~~text
gcd(48,18)
= gcd(18,12)
= gcd(12,6)
= gcd(6,0)
= 6
~~~

`BigInteger.gcd()` returns the nonnegative GCD and handles inputs well beyond `long`.

### Fast Exponentiation and Modulo

For exact `a^n`, `BigInteger.pow(int)` works when `n` is a nonnegative `int`.

For `a^n mod m`, **`BigInteger.modPow(exponent,modulus)`** computes the remainder without building the giant integer `a^n`.

Example:

**`2^1000 mod 1000000007 = 688423210`**.

When the exponent itself is a giant `BigInteger`, `modPow` avoids constructing full integer powers.

### Negative Exponents

Computing `a^(-n)` as a rational number rarely yields an integer. Under a positive modulus, negative exponents are defined only when `a` has a modular inverse. Never flip a negative exponent to positive while omitting the inverse existence check.

## 22. Storage, Transport, and Rounding Hazards

### Decimal Strings as a Safe Interchange Format

When two systems use different numeric types, sending large integers as **decimal `String`s** prevents an intermediary from parsing them as `float/double` and rounding.

Example JSON payload:

~~~json
{
  "hugeInteger": "9223372036854775808"
}
~~~

When consumers may lack native arbitrary-precision integer support, this is far safer than:

~~~json
{
  "hugeInteger": 9223372036854775808
}
~~~

where a consumer might decode JSON numbers into IEEE-754 `double`.

### Separating Value from Formatting

If a user enters `"+0000123"`, `BigInteger` or `BigDec` normalizes it to **`123`**. If the input is an identifier whose leading zeros carry meaning, store **`rawText`** alongside it.

### Serializing Negative Values

If transmitting bytes:

- Specify signed vs. unsigned.
- Specify big-endian vs. little-endian.
- Specify fixed width vs. variable length.
- Verify signs, leading zero bytes, and canonical encoding.

If transmitting decimal strings:

- Specify whether `'+'` is allowed.
- Specify leading-zero handling.
- Specify `-0` normalization.
- Cap maximum input size to protect resources.

### Resource Limits

A 100-million-digit input can consume massive RAM and CPU, even if the type theoretically supports arbitrary precision. Production systems should enforce input length, output size, and execution time limits aligned with service SLAs.

## 23. Common Pitfalls with Huge Integers

1. **Parsing a huge number with `Long.parseLong`** when input can exceed `long`.
2. **Adding/multiplying in `long` before converting to `BigInteger`**, losing data to overflow.
3. **Using `double` for exact integers**, dropping low bits.
4. **Assuming JSON numbers preserve every digit** across all consumer languages.
5. **Conflating numeric values with zero-padded identifiers**.
6. **Storing limbs little-endian yet printing from index `0`**, reversing digit chunks.
7. **Forgetting to zero-pad lower limbs to 9 digits in `toString`**, corrupting magnitude.
8. **Allowing `limb≥BASE` or negative limbs**, breaking representation invariants.
9. **Not trimming high-order zero limbs**, creating duplicate representations.
10. **Not normalizing `-0` to `0`**, breaking `compareTo/equals`.
11. **Skipping character validation in `parse`**, accepting spaces or letters.
12. **Calling `Integer.parseInt` on the entire large number**, overflowing `int`.
13. **Multiplying two `int`s before assigning to `long`**, overflowing before widening.
14. **Dropping the final `carry` in addition**, losing the top limb.
15. **Propagating `borrow` incorrectly in subtraction**, corrupting high digits.
16. **Calling magnitude subtraction when `|A|<|B|`**, producing invalid output.
17. **Forgetting to flip the sign when adding opposite-sign numbers with `|B|>|A|`**, returning the wrong sign.
18. **Not handling `A+(-A)=0`**, leaving `-0`.
19. **Placing limb products at `i+j+1` instead of `i+j`**, shifting scale.
20. **Overwriting `out[i+j]` instead of adding to it during multiplication**, dropping prior partial products.
21. **Forgetting to propagate `carry` after the `j` loop**, truncating high limbs of the product.
22. **Dividing from low limb to high limb**, violating long-division order.
23. **Using `int` for `rem·BASE` in division**, causing overflow.
24. **Forgetting `divisor>0` in `divideByPositiveInt`**, violating preconditions.
25. **Assuming `BigInteger.remainder` and `BigInteger.mod` behave identically on negatives**, getting wrong remainders.
26. **Comparing `BigInteger` objects with `==`**, testing reference identity instead of value.
27. **Calling `BigInteger.add/multiply` and discarding the return value**, forgetting immutability.
28. **Calling `longValue()` on values larger than `long` without checking**, silently truncating bits.
29. **Using `BigInteger` instead of `BigDecimal` for fractional decimals**, losing scale.
30. **Treating `BigInteger.toByteArray()` as unsigned bytes**, hitting sign-bit bugs.
31. **Dropping a leading zero byte in `BigInteger` round-trips** when a protocol requires fixed width.
32. **Assuming `BigInteger` cannot run out of RAM**, ignoring resource bounds.
33. **Assuming big-integer multiplication is always `O(L)`**, forgetting schoolbook `O(L²)`.
34. **Rolling custom multiplication/division for production without independent tests**, risking carry/borrow edge bugs.
35. **Not checking for `null`, empty, or sign-only inputs**, causing confusing failures.
36. **Skipping the `A=B·Q+R` invariant check in division**, missing remainder bugs.
37. **Using `Math.abs(Long.MIN_VALUE)`** without realizing negation overflows on `long`.
38. **Estimating byte size from decimal character count**, confusing string length with binary bit length.

## 24. Independent Verification and Property-Based Testing

When implementing `BigDec`, the best QA oracle is **`java.math.BigInteger`** because both use independent internal representations.

For each random signed decimal pair `A,B`:

1. Parse with both `BigDec` and `BigInteger`.
2. Compare `BigDec.toString()` with `BigInteger.toString()`, including leading-zero inputs.
3. Compare **`compareTo`**.
4. Compare **`A+B`**.
5. Compare **`A−B`**.
6. Compare **`A·B`**.
7. Pick positive `int` divisor `d>0` and compare **`A/d`**, **`A%d`** against `BigInteger.divideAndRemainder`.
8. Assert **`A=d·Q+R`** and **`|R|<d`**.
9. Check **`A+(-A)=0`**.
10. Check **`A·0=0`**, **`A·1=A`**, **`A−A=0`**.
11. Check **commutativity** of addition and multiplication.
12. Check that two equal-valued objects have identical **`equals/hashCode`**, without requiring reference equality.

### Crucial Test Families

| Input | Purpose |
| --- | --- |
| `"0"`, `"-0"`, `"+0000"` | Canonical zero |
| `"1"`, `"-1"` | Sign and identity |
| `"999999999"`, `"1"` | Carry across `BASE` boundary |
| `"1000000000"`, `"1"` | Borrow across `BASE` boundary |
| `"999999999999999999"` | Multi-limb product near `BASE` |
| 40–100 digits of unequal lengths | Asymmetric-length add/sub/mul |
| `A` and `-A` | Addition canceling to `0` |
| `A=B` | Subtraction canceling to `0` |
| `A<B` | Subtraction sign handling |
| Negative `A`, `d>0` | Signed quotient and remainder |
| `d=1`, `d` near `Integer.MAX_VALUE` | Small-divisor boundaries |
| Numbers with internal zero limbs | Output zero-padding correctness |
| `"+"` or `"-"` alone | Parser must reject |
| Strings with spaces/commas | Parser must reject |
| `2^1000 mod 1000000007` | `BigInteger.modPow` |

### Oracle for Multiplication

Never test a schoolbook multiplier against another schoolbook multiplier using the same carry loop, as both can share the same bug. `BigInteger.multiply` validates the entire output independently.

### Verifying Signed Division

For negative `A`, `BigInteger.remainder` can be negative. Compare against **truncation-toward-zero semantics**, never using positive `mod` as an oracle for `remainder`.

### Verifying Immutability

Save string copies of `A,B` before add/multiply/divide; run the operation, then verify `A,B` stayed unchanged. If a limb array were shared and mutated in place, aliasing bugs could corrupt operands even if the first output looked right.

## 25. Self-Study Questions and Exercises

**Question 1.** Why can't `Long.MAX_VALUE+1` fit in `long`?  
**Answer:** It exceeds the 64-bit signed maximum; use `BigInteger` for exact values.

**Question 2.** `BASE=10^9`; what integer does little-endian `[5,3]` represent?  
**Answer:** `3·10^9+5=3000000005`.

**Question 3.** Why must lower limbs be zero-padded to 9 digits when formatting?  
**Answer:** Each limb carries weight `BASE^i`; skipping padding drops intermediate zero digits between chunks.

**Question 4.** What must be handled when adding two limbs?  
**Answer:** Carry modulo `BASE`, storing `sum mod BASE` and propagating `carry` to the next limb.

**Question 5.** Is magnitude subtraction safe when `A<B`?  
**Answer:** No; reverse the subtraction direction and adjust the result's sign.

**Question 6.** At which position does schoolbook multiplication accumulate `a[i]·b[j]`?  
**Answer:** Limb `i+j`, adding to the existing value and carry.

**Question 7.** With `BASE=10^9`, why can two limbs be multiplied safely in `long`?  
**Answer:** Their product is under `10^18`, whereas `Long.MAX_VALUE` is roughly `9.22×10^18`.

**Question 8.** From which end does long division traverse limbs?  
**Answer:** From highest limb down to lowest, carrying the remainder down to the next position.

**Question 9.** What quotient and remainder does `-100/7` give under truncation toward zero?  
**Answer:** `Q=-14`, `R=-2`.

**Question 10.** What is the canonical nonnegative `-100 mod 7`?  
**Answer:** `5`.

**Question 11.** Is `BigInteger` immutable?  
**Answer:** Yes; `add/multiply` return new objects without modifying the original.

**Question 12.** Why can `new BigInteger(bytes)` return a negative number?  
**Answer:** The default constructor interprets `byte[]` as signed two's complement.

**Question 13.** Which constructor reads unsigned magnitude from `byte[]`?  
**Answer:** `new BigInteger(1, bytes)` with big-endian magnitude bytes.

**Question 14.** Does `BigInteger.toByteArray()` preserve a fixed input byte width?  
**Answer:** No; it emits minimal-length two's-complement bytes.

**Question 15.** Distinguish `BigInteger` from `BigDecimal`?  
**Answer:** `BigInteger` holds integers only; `BigDecimal` pairs an unscaled integer with a scale for exact decimals.

**Question 16.** When computing `2^1000 mod 1000000007`, which API should you use?  
**Answer:** `BigInteger.modPow`.

**Question 17.** Why avoid JavaScript `Number` for arbitrary 64-bit IDs?  
**Answer:** IEEE-754 `double` cannot represent all integers beyond its 53-bit significand accurately.

**Question 18.** `A` has 40 digits; why not call `Long.parseLong(A)`?  
**Answer:** `long` holds at most 19 decimal digits positively; use `BigInteger` or chunked parsing.

**Question 19.** Why must an immutable `BigDec` constructor copy `int[]`?  
**Answer:** To stop callers holding the original reference from mutating the array and corrupting the object.

**Question 20.** Is `divideByPositiveInt` sufficient to divide two arbitrary `BigDec`s?  
**Answer:** No; it only supports a positive `int` divisor; general long division or `BigInteger` is needed.

## 26. Summary and Application Checklist

When a problem involves **integers exceeding machine word width**, follow these steps:

1. **Identify the data semantics:** exact integer, scaled decimal, or formatted identifier string?
2. When Java allows standard library classes, prefer **`BigInteger`** for very large integers.
3. Convert to `BigInteger` **before any addition/multiplication that could overflow**.
4. When implementing manually, pick a limb base whose accumulated products fit safely in the intermediate type (e.g., `BASE=10^9` with `long`).
5. Maintain invariants: **`sign ∈ {-1,0,+1}`**, limbs in `[0,BASE−1]`, no trailing high zero limbs.
6. Add from lowest limb upward with carry; subtract with borrow after ordering magnitudes.
7. Multiply schoolbook at `i+j`, keeping existing `out[i+j]` and `carry`.
8. Divide by a positive `int` from highest limb downward; verify **`A=dQ+R`**.
9. Distinguish **signed `remainder`** from **nonnegative `mod`**.
10. For parsing/serialization, specify radix, signs, leading zeros, UTF-8/byte order, and field widths.
11. Use **`equals/compareTo`**, never `==` on big-integer objects.
12. For unsigned byte protocols, guard against two's-complement sign interpretation.
13. Analyze complexity in terms of **limb count**, never assuming `BigInteger` arithmetic is `O(1)`.
14. Enforce resource limits if user inputs can grow arbitrarily huge.
15. Test using **`BigInteger` as an independent oracle** across hundreds or thousands of random cases and edge cases.

**Conclusion:** integers beyond machine word width are not mysterious; they simply **replace one machine word with multiple limbs**, follow exact arithmetic rules, and enforce canonical invariants. Understanding limb representations illuminates how `BigInteger` libraries work, guides safe API usage, and prevents subtle precision and overflow bugs.
