# `compareUnsigned`, `divideUnsigned`, and `remainderUnsigned` in Java

## 1. Goal: interpreting integer bits with unsigned semantics

Java's primitive types `byte`, `short`, `int`, and `long` are **signed**. Sometimes you read 32 or 64 bits from a network packet, binary file, hash code, version number, or counter supplied by another system whose specification defines that bit sequence as an **unsigned integer**.

A single bit sequence can carry two meanings:

- For `int`, the 32 bits `0xFFFFFFFF` print as `-1` in signed decimal, yet **4,294,967,295** in unsigned decimal.
- For `long`, the 64 bits `0xFFFFFFFFFFFFFFFF` print as `-1` in signed decimal, yet **18,446,744,073,709,551,615** in unsigned decimal.
- For an `int` whose highest bit is 1, operators `<`, `/`, and `%` default to **signed semantics**, not the unsigned semantics of the external data specification.

Since **Java 8**, `java.lang.Integer` and `java.lang.Long` provide three core static methods:

```java
Integer.compareUnsigned(int x, int y);
Integer.divideUnsigned(int dividend, int divisor);
Integer.remainderUnsigned(int dividend, int divisor);

Long.compareUnsigned(long x, long y);
Long.divideUnsigned(long dividend, long divisor);
Long.remainderUnsigned(long dividend, long divisor);
```

All three API groups remain present in modern Java SE. They **do not create new unsigned primitive types**. Instead, they take existing `int` or `long` values and **interpret those same bits as unsigned** for that specific operation.

This lesson belongs to the parent topic **"Arithmetic"** and the direct subtopic **"compareUnsigned, divideUnsigned, remainderUnsigned"** in the Java 8 module. It explains how to use both `Integer` and `Long` variants properly, why results can look negative when printed with ordinary methods, common pitfalls, and how to test them. Examples use current APIs; the full program compiles on **JDK 17+**.

### What will you learn?

1. Distinguish **bit pattern**, **signed value**, and **unsigned interpretation**.
2. Understand 32-bit unsigned range, 64-bit unsigned range, and the role of the sign bit.
3. Use `Integer.compareUnsigned` and `Long.compareUnsigned` to compare accurately when inputs have their highest bit set.
4. Use `divideUnsigned` and `remainderUnsigned` instead of `/` and `%` when specifications state unsigned.
5. Understand that returned quotients/remainders **remain `int` or `long`**, which can print as negative if larger than signed max.
6. Format/parse unsigned decimals with `toUnsignedString` and `parseUnsignedInt`/`Long`.
7. Know when `Integer.toUnsignedLong` suffices and when `BigInteger` is required.
8. Avoid mistaking `>>>` for a general solution to all unsigned division problems.
9. Use unsigned remainder for bucket hashing with divisor validation and understand distribution limits.
10. Verify results against `BigInteger` to avoid wrong expectations caused by signed display.
11. Handle division by zero, out-of-range inputs, and mixed-width conversions.
12. Evaluate risks when passing unsigned numbers across JSON, databases, or external APIs.

## 2. Java stores bits; "signed/unsigned" is an interpretation

At the bit level, an `int` has **32 bits** and a `long` has **64 bits**. When treated as signed, Java uses **two's complement**: the highest bit contributes a negative weight if set.

| Type / interpretation | Bit sequence | Arithmetic value range |
| --- | --- | --- |
| `int` signed | 32 | -2^31 to 2^31 - 1 |
| `int` unsigned | Same 32 bits | 0 to 2^32 - 1 |
| `long` signed | 64 | -2^63 to 2^63 - 1 |
| `long` unsigned | Same 64 bits | 0 to 2^64 - 1 |

Java has no separate `uint` or `ulong` primitives. In the table, "unsigned `int`" and "unsigned `long`" mean **interpreting the bit sequence** of an `int`/`long` over the unsigned domain, not declaring a new type.

### 2.1. Example: `-1` is literally all 1 bits

```java
int bits32 = -1;
long bits64 = -1L;

System.out.println(bits32);                       // -1
System.out.println(Integer.toUnsignedString(bits32)); // 4294967295

System.out.println(bits64);                       // -1
System.out.println(Long.toUnsignedString(bits64));    // 18446744073709551615
```

**No bits changed.** The two `toUnsignedString` methods simply format the same bit pattern under a different interpretation.

### 2.2. The sign bit is not "unused garbage data"

If a packet specification states that 32 bits represent an unsigned sequence number, the highest bit **is part of the value**. When it is 1, Java may view that `int` as negative, yet this **does not mean the data is corrupted**.

Example:

```java
int minAsSigned = Integer.MIN_VALUE;  // -2147483648
System.out.println(Integer.toUnsignedString(minAsSigned));
// 2147483648.
```

The bit pattern `0x80000000` is negative as signed, yet `2^31` as unsigned. Likewise, `Long.MIN_VALUE` represents unsigned **9,223,372,036,854,775,808**, i.e. `2^63`.

### 2.3. Notation convention `U32` and `U64`

To keep operations unambiguous, denote:

- `U32(x)`: view the 32 bits of `int x` as a number from `0` to `2^32 - 1`.
- `U64(x)`: view the 64 bits of `long x` as a number from `0` to `2^64 - 1`.

Example:

```text
x (int) = -1
U32(x)  = 4_294_967_295

y (long) = -1L
U64(y)   = 18_446_744_073_709_551_615
```

Mathematically, for negative signed values, `U32(x) = x + 2^32` and `U64(y) = y + 2^64`. This is **mathematical notation**, not a recommendation to write `2^32` in Java (`^` in Java is bitwise XOR, **not** exponentiation).

## 3. The three core methods: similar signatures, different operations

| Method | Inputs | Return value | Meaning |
| --- | --- | --- | --- |
| `Integer.compareUnsigned(x,y)` | Two `int`s | Negative/0/positive `int` | Compares 32-bit unsigned order |
| `Integer.divideUnsigned(a,b)` | Two `int`s | `int` | Quotient of two 32-bit unsigned integers |
| `Integer.remainderUnsigned(a,b)` | Two `int`s | `int` | Remainder of two 32-bit unsigned integers |
| `Long.compareUnsigned(x,y)` | Two `long`s | Negative/0/positive `int` | Compares 64-bit unsigned order |
| `Long.divideUnsigned(a,b)` | Two `long`s | `long` | Quotient of two 64-bit unsigned integers |
| `Long.remainderUnsigned(a,b)` | Two `long`s | `long` | Remainder of two 64-bit unsigned integers |

**Common point of confusion:** `Long.compareUnsigned(...)` returns **`int`**, not `long`, because comparison only indicates less-than/equal/greater-than. By contrast, `Long.divideUnsigned` and `Long.remainderUnsigned` return `long` to hold 64 result bits.

**Two `compareUnsigned` calls do not share signed order.** Bit patterns that are negative when signed are ordered **above** values whose highest bit is 0 in unsigned order.

## 4. `Integer.compareUnsigned`: 32-bit unsigned comparison

Signature since Java 8:

```java
public static int compareUnsigned(int x, int y)
```

Return contract:

- A **negative** `int` when `U32(x) < U32(y)`.
- `0` when both bit patterns are equal.
- A **positive** `int` when `U32(x) > U32(y)`.

### 4.1. Signed vs. unsigned example

```java
int a = -1;
int b = 1;

System.out.println(Integer.compare(a, b));         // -1.
System.out.println(Integer.compareUnsigned(a, b)); // 1.
```

Under signed semantics, `-1 < 1`. Under unsigned semantics, `4_294_967_295 > 1`. Hence both comparisons are correct **under different interpretations**.

A common mistake is seeing `a` negative and concluding it is "smaller" in every protocol. If the protocol specifies `uint32`, use unsigned order.

### 4.2. `Integer.MIN_VALUE` vs. `Integer.MAX_VALUE`

```java
int highBitSet = Integer.MIN_VALUE; // U32 = 2147483648.
int highBitClear = Integer.MAX_VALUE; // U32 = 2147483647.

boolean greaterAsUnsigned =
        Integer.compareUnsigned(highBitSet, highBitClear) > 0;
// true.
```

This marks the boundary between the two halves of the 32-bit space. Signed order puts `Integer.MIN_VALUE` lowest; unsigned order places it **immediately after `Integer.MAX_VALUE`**.

### 4.3. Check only the sign of the result

Never write business logic depending on `compareUnsigned(x,y) == 1` or `== -1`. Javadoc promises **negative/0/positive**, not a specific magnitude. Write:

```java
if (Integer.compareUnsigned(x, y) < 0) {
    // x precedes y in unsigned order.
}
```

This is a snippet inside a method with `x`/`y` already declared.

### 4.4. Bit-level equivalent of the comparison

For specific `int` values, you can understand unsigned comparison as flipping the highest bit of both operands and doing a signed comparison:

```java
int unsignedOrdering =
        Integer.compare(x ^ Integer.MIN_VALUE,
                        y ^ Integer.MIN_VALUE);
```

Under two's-complement ordering, the result has the same sign as `Integer.compareUnsigned(x,y)`. In production code, prefer **`compareUnsigned`** for clarity and to avoid bugs in hand-rolled logic.

## 5. `Long.compareUnsigned`: 64-bit unsigned comparison

Signature:

```java
public static int compareUnsigned(long x, long y)
```

Example:

```java
long x = -1L; // U64 = 18446744073709551615.
long y = 1L;

System.out.println(Long.compare(x, y));          // -1.
System.out.println(Long.compareUnsigned(x, y));  // 1.
```

Crucial point: `18_446_744_073_709_551_615` is **greater than `Long.MAX_VALUE`**. Java `long` cannot store it as a signed non-negative value; therefore you keep all 64 bits inside a `long` and compare via `Long.compareUnsigned`.

### 5.1. `Long.MIN_VALUE` is `2^63` in unsigned

```java
long highBitSet = Long.MIN_VALUE;
long highBitClear = Long.MAX_VALUE;

boolean larger =
        Long.compareUnsigned(highBitSet, highBitClear) > 0;
// true.
```

This is a useful boundary test: if an unsigned comparator returns the opposite result, it has a bug on the sign-bit boundary.

### 5.2. Sorting a list of unsigned `long`s

```java
List<Long> values = new ArrayList<>(
        List.of(-1L, 0L, Long.MIN_VALUE, Long.MAX_VALUE));

values.sort(Long::compareUnsigned);
```

After sorting, elements in ascending unsigned order are: `0`; `Long.MAX_VALUE`; `Long.MIN_VALUE`; `-1L` (when printed signed, the third and fourth appear negative, yet their unsigned bit ordering is exact).

**Never use `Long::compare` or default `Long.compareTo`** when sorting a `uint64` field. Java's natural comparator for `Long` is signed.

## 6. `Integer.divideUnsigned`: 32-bit unsigned division

Signature:

```java
public static int divideUnsigned(int dividend, int divisor)
```

It returns the **quotient** of `U32(dividend) / U32(divisor)` as a **32-bit `int`**.

Example:

```java
int x = -1;
int divisor = 10;

int signedQuotient = x / divisor;
int unsignedQuotient = Integer.divideUnsigned(x, divisor);

System.out.println(signedQuotient); // 0.
System.out.println(Integer.toUnsignedString(unsignedQuotient));
// 429496729.
```

Explanation:

```text
Signed:    -1 / 10 = 0           (Java integer division truncates toward 0).
Unsigned:  4294967295 / 10 = 429496729, remainder 5.
```

Same bit patterns, different arithmetic interpretations. Never replace `divideUnsigned` with `/` when the data is unsigned and the highest bit can be set.

### 6.1. The quotient can be stored as a negative `int`

Special case:

```java
int q = Integer.divideUnsigned(-1, 1);

System.out.println(q);                           // -1.
System.out.println(Integer.toUnsignedString(q)); // 4294967295.
```

The mathematical quotient is 4,294,967,295, yet the method returns **`int`**, not `long`. It returns the bit pattern `0xFFFFFFFF`, which `System.out.println(int)` formats signed as `-1`.

This **does not mean the division failed or overflowed outside its contract**. Continue using unsigned semantics when processing or displaying the result.

### 6.2. A signed-negative divisor can still be valid

```java
int dividend = -1; // U32 = 4294967295.
int divisor = -2;  // U32 = 4294967294.

int quotient = Integer.divideUnsigned(dividend, divisor);
System.out.println(quotient); // 1.
```

Although `divisor < 0` when signed, it is **not negative as unsigned**. It is a huge non-zero number and completely valid as a divisor.

Do not write a broken guard `if (divisor <= 0) throw ...` for unsigned data, because that rejects half of the valid range. If business logic requires a small divisor, check against the specified **unsigned bounds**.

### 6.3. Divisor equal to 0

Just like ordinary integer division, `Integer.divideUnsigned(a, 0)` throws `ArithmeticException`. It does not return 0, saturate to MAX, or return the dividend automatically.

```java
try {
    int q = Integer.divideUnsigned(7, 0);
} catch (ArithmeticException error) {
    // Invalid input data or division condition.
}
```

In production, if the divisor comes from a request or configuration, validate `divisor != 0` and raise a domain-contextual error. Do not invent a "special unsigned value" for division by zero.

## 7. `Integer.remainderUnsigned`: 32-bit unsigned remainder

Signature:

```java
public static int remainderUnsigned(int dividend, int divisor)
```

It returns the remainder under unsigned division. For any non-zero unsigned divisor:

```text
U32(dividend) = U32(divisor) * U32(quotient) + U32(remainder)
0 <= U32(remainder) < U32(divisor)
```

This is an **unsigned arithmetic relation**, not ordinary Java signed comparison.

Example:

```java
int signedRemainder = -1 % 10; // -1.
int unsignedRemainder = Integer.remainderUnsigned(-1, 10);

System.out.println(signedRemainder);                    // -1.
System.out.println(Integer.toUnsignedString(unsignedRemainder)); // 5.
```

Since `4_294_967_295 = 10 * 429_496_729 + 5`, the unsigned remainder is 5. The `%` operator on `int` uses signed operands and ties the sign to the dividend.

### 7.1. The remainder can print as a negative `int` when signed

If the unsigned divisor is large, a valid unsigned remainder can have the sign bit set:

```java
int dividend = -1;                  // U32 = 4294967295.
int divisor = Integer.MIN_VALUE;    // U32 = 2147483648.

int remainder = Integer.remainderUnsigned(dividend, divisor);
// U32(remainder) = 2147483647, which happens to stay positive here.
```

Any valid remainder must be **unsigned-less than the divisor**, yet the divisor can exceed `Integer.MAX_VALUE`, so in principle the remainder can fall into the signed-negative half depending on inputs. Do not check `remainder >= 0` to verify validity; check `Integer.compareUnsigned(remainder, divisor) < 0`.

### 7.2. Do not confuse with `Math.floorMod`

`Math.floorMod(int,int)` computes modulus based on **signed** values and floor rounding, not unsigned bit-pattern interpretation.

Example with the 32-bit high bit set:

```java
int x = Integer.MIN_VALUE;
System.out.println(x % 10);                         // -8.
System.out.println(Math.floorMod(x, 10));            // 2.
System.out.println(Integer.remainderUnsigned(x, 10)); // 8.
```

All three results differ:

- `x % 10` is the remainder for a negative signed dividend, giving `-8`.
- `floorMod` gives `2` because it interprets signed `-2,147,483,648`.
- `remainderUnsigned` gives `8` because it interprets that same bit pattern as unsigned `2,147,483,648`.

**Never swap one API for another merely to "get a non-negative remainder".** Choose based on **the data's true semantics**.

## 8. `Long.divideUnsigned`: 64-bit unsigned division

Signature:

```java
public static long divideUnsigned(long dividend, long divisor)
```

Especially valuable for unsigned 64-bit values that cannot be represented as positive signed `long`.

Example:

```java
long bits = -1L; // 2^64 - 1 unsigned.

long quotient = Long.divideUnsigned(bits, 10L);
long remainder = Long.remainderUnsigned(bits, 10L);

System.out.println(Long.toUnsignedString(quotient));
// 1844674407370955161.
System.out.println(Long.toUnsignedString(remainder));
// 5.
```

Relation:

```text
18446744073709551615 = 10 * 1844674407370955161 + 5
```

Using `bits / 10L` directly treats `bits` as `-1L`, giving signed quotient `0` — completely wrong.

### 8.1. `Long.divideUnsigned` quotient can still print negative

```java
long q = Long.divideUnsigned(-1L, 1L);

System.out.println(q);                       // -1.
System.out.println(Long.toUnsignedString(q)); // 18446744073709551615.
```

Inspect the **bit pattern of the result**, not just signed decimal formatting. When comparing two unsigned quotients further, use `Long.compareUnsigned`.

### 8.2. `Long.MIN_VALUE` and divisor `3`

```java
long value = Long.MIN_VALUE;

System.out.println(Long.toUnsignedString(value));
// 9223372036854775808.

System.out.println(Long.toUnsignedString(
        Long.divideUnsigned(value, 3L)));
// 3074457345618258602.

System.out.println(Long.toUnsignedString(
        Long.remainderUnsigned(value, 3L)));
// 2.
```

This is a great test because signed `Long.MIN_VALUE` is deeply negative, whereas unsigned it sits at exactly `2^63`.

### 8.3. A divisor with the sign bit set is valid

```java
long numerator = -1L;
long divisor = Long.MIN_VALUE;

long quotient = Long.divideUnsigned(numerator, divisor);
// 1.

long remainder = Long.remainderUnsigned(numerator, divisor);
// Long.MAX_VALUE, i.e. unsigned 9223372036854775807.
```

A signed-negative divisor is not an error: the unsigned divisor here is `2^63`. Division fails only when **the divisor bit pattern is 0**.

## 9. `Long.remainderUnsigned`: 64-bit unsigned modulo

Signature:

```java
public static long remainderUnsigned(long dividend, long divisor)
```

Returns the remainder in **64-bit unsigned arithmetic**. Never use `%` when either dividend or divisor can have its sign bit set and the protocol requires unsigned semantics.

```java
long raw = -1L;

long signedRemainder = raw % 10L; // -1.
long unsignedRemainder =
        Long.remainderUnsigned(raw, 10L); // 5.
```

If a `long` represents an unsigned ID or hash in a protocol, mapping to a bucket with `Long.remainderUnsigned(hash, bucketCount)` may be appropriate.

### 9.1. Both remainder and quotient are always `long` bit patterns

Do not write:

```java
long q = Long.divideUnsigned(raw, divisor);
if (q < 0) {
    throw new IllegalStateException("Quotient overflow");
}
```

The bug in this thinking: signed `q < 0` does not mean the **unsigned** quotient is invalid. A quotient exceeding `Long.MAX_VALUE` is returned as a `long` with the highest bit set. Evaluate it using `Long.toUnsignedString(q)` or `Long.compareUnsigned`.

### 9.2. When remainder is non-negative for small divisors

When `divisor` is a **small** positive signed number (such as 10 or a positive bucket count), the unsigned remainder always lies in `0 .. divisor-1`, so it is also a non-negative `long`. Yet for a divisor with the sign bit set, the remainder can lie in the signed-negative half. Thus the claim "`remainderUnsigned` always returns a non-negative number when printed with `System.out.println`" is **false in general**.

## 10. Mathematical properties to remember

For bit width `w=32` or `w=64`, with non-zero divisor:

```text
UnsignedDividend = UnsignedDivisor * UnsignedQuotient
                 + UnsignedRemainder
0 <= UnsignedRemainder < UnsignedDivisor
```

This is **unbounded mathematical arithmetic**; to verify it in Java when `w=64` with large numbers, use `BigInteger`, since not every product fits in signed `long`.

### 10.1. Remainder when divisor exceeds dividend

If `Integer.compareUnsigned(a,b) < 0` and `b != 0`, then:

```java
Integer.divideUnsigned(a, b) == 0
Integer.remainderUnsigned(a, b) == a
```

The same holds for `Long`. For example, `U32(1) < U32(-1)`, so `Integer.divideUnsigned(1,-1) == 0` and `remainderUnsigned(1,-1)==1`.

Never use signed `a < b` to decide this case, because `b` may be signed-negative yet unsigned-huge.

### 10.2. Addition, subtraction, and multiplication produce identical bit results modulo `2^w`

Javadoc for `Integer.divideUnsigned` and `Long.divideUnsigned` explains that in two's-complement arithmetic, **addition, subtraction, and multiplication** at the same bit width produce identical bitwise results whether operands are viewed as signed or unsigned **modulo `2^w`**. Therefore there are no separate `addUnsigned`, `subtractUnsigned`, or `multiplyUnsigned` APIs for those basic operations.

Example:

```java
int result = -1 + 1;
System.out.println(result); // 0.
```

This is also the unsigned addition `4_294_967_295 + 1` **wrapping modulo `2^32` to 0**. If business logic **forbids** wrap-around, use a wider type (`long` for unsigned `int`) or `BigInteger` (for unsigned `long`) and check bounds.

### 10.3. Why do division and remainder need separate APIs?

Division yields answers that depend on numeric interpretation (e.g. signed `-1/10 = 0`, unsigned `4294967295/10 = 429496729`). Remainders differ too. Thus Java provides `divideUnsigned` and `remainderUnsigned` rather than expecting `/` and `%` to guess.

### 10.4. Division by 0 is always invalid

`Integer.divideUnsigned(x,0)`, `Integer.remainderUnsigned(x,0)`, `Long.divideUnsigned(x,0L)`, and `Long.remainderUnsigned(x,0L)` all throw `ArithmeticException`. There is no notion of "unsigned remainder mod 0 equals x".

## 11. Formatting results properly: `toUnsignedString`

If you write unsigned values to logs, JSON, SQL/text, CSV, or HTTP responses, format them properly:

```java
int unsigned32Bits = -1;
String decimal32 = Integer.toUnsignedString(unsigned32Bits);
// "4294967295".

long unsigned64Bits = -1L;
String decimal64 = Long.toUnsignedString(unsigned64Bits);
// "18446744073709551615".
```

Never write:

```java
String wrong32 = Integer.toString(unsigned32Bits); // "-1".
String wrong64 = Long.toString(unsigned64Bits);    // "-1".
```

Those two strings are **wrong for unsigned semantics**, not bugs in `toString`. Pick the formatter matching the data contract.

### 11.1. Formatting with a radix

`Integer.toUnsignedString(int value, int radix)` and `Long.toUnsignedString(long value,int radix)` format in base 2, 8, 10, 16, or other valid radices.

```java
int bits = -1;

System.out.println(Integer.toUnsignedString(bits, 16));
// ffffffff.

long longBits = -1L;
System.out.println(Long.toUnsignedString(longBits, 16));
// ffffffffffffffff.
```

Hex display helps with bit masks, packet fields, file formats, and debugging. Never confuse hex string representation with a new unsigned primitive type.

### 11.2. Do not write unsigned max as a signed `long` literal

This is **invalid**:

```java
// long maxUnsigned = 18446744073709551615L; // Compile error: out of range.
```

Instead, if you need the max unsigned64 bit pattern:

```java
long maxUnsignedBits =
        Long.parseUnsignedLong("18446744073709551615");
// raw signed value is -1L.
```

Real data usually comes from networks, files, or parsed inputs, eliminating the need to hardcode literals outside the signed range.

## 12. Parsing unsigned values: large decimals, same bits

Java 8 APIs:

```java
int raw32 = Integer.parseUnsignedInt("4294967295");
long raw64 = Long.parseUnsignedLong("18446744073709551615");

System.out.println(raw32); // -1.
System.out.println(raw64); // -1.
```

Both values were parsed accurately within the **unsigned range**, yet Java stores them in `int`/`long` with the corresponding bit patterns. To output decimal text back to users, call `toUnsignedString`.

### 12.1. Out-of-range values are rejected

```java
Integer.parseUnsignedInt("4294967296");
// NumberFormatException: exceeds 2^32 - 1.

Long.parseUnsignedLong("18446744073709551616");
// NumberFormatException: exceeds 2^64 - 1.
```

This is **intentionally failing code**, not a happy path. An unsigned parser must reject out-of-range values, even though `BigInteger` could parse those strings.

### 12.2. Strings with a minus sign are invalid unsigned decimals

```java
Long.parseUnsignedLong("-1"); // NumberFormatException.
```

`"-1"` is **not the same** as `"18446744073709551615"` in input contract: the first is a negative signed decimal; the second is maximum unsigned decimal. Even though both can map to the same bit pattern under an explicit conversion, the unsigned parser rejects the minus sign.

### 12.3. Parse using the format's radix

```java
int bits = Integer.parseUnsignedInt("ffffffff", 16);
long longBits = Long.parseUnsignedLong("ffffffffffffffff", 16);
```

Both produce the `-1` bit pattern. If input has a `0x` prefix, do not assume `parseUnsignedInt(...,16)` strips it automatically: parse per application protocol and handle prefixes explicitly.

### 12.4. Round-trip can be tested accurately

For any raw `int`:

```java
int original = -1;
int parsed = Integer.parseUnsignedInt(
        Integer.toUnsignedString(original));
boolean sameBits = original == parsed; // true.
```

Same for `long`. This is a reliable check when serializing unsigned values to text and reading them back: **all 32 or 64 bits must round-trip**, regardless of signed decimal appearance.

## 13. `Integer.toUnsignedLong`: exact bridge from 32-bit unsigned to `long`

Signed Java `long` has maximum `Long.MAX_VALUE`, vastly larger than `2^32 - 1`. Hence the entire 32-bit unsigned range **is exactly representable as non-negative `long` values**.

Java 8 API:

```java
int raw = -1;

long unsignedValue = Integer.toUnsignedLong(raw);
System.out.println(unsignedValue); // 4294967295.
```

This is ideal when you want to:

- Perform arithmetic on a `uint32` field in the unsigned range without raw bit manipulation.
- Combine with `long` arithmetic and range checks.
- Serialize accurately to decimal in Java.
- Obtain a non-negative value from 4 bytes loaded into an `int`.

### 13.1. Ordinary casting is wrong for negative `int`s

```java
int raw = -1;

long signExtended = (long) raw;              // -1.
long zeroExtended = Integer.toUnsignedLong(raw); // 4294967295.
```

`(long)raw` performs **sign extension**, preserving the raw signed value. `toUnsignedLong` performs **zero extension**, preserving the lower 32 bits and setting the upper 32 bits to 0.

Bit-level equivalent when understanding bits:

```java
long masked = raw & 0xFFFF_FFFFL;
// Same result as Integer.toUnsignedLong(raw).
```

Prefer `toUnsignedLong` because its intent is direct.

### 13.2. When can unsigned `int` division use `long` arithmetic?

If you convert **both operands** to non-negative `long` using `Integer.toUnsignedLong`, `/` and `%` on `long` give the same mathematical results as 32-bit unsigned division/remainder:

```java
int rawDividend = -1;
int rawDivisor = 10;

long a = Integer.toUnsignedLong(rawDividend);
long b = Integer.toUnsignedLong(rawDivisor);

long quotient = a / b;  // 429496729.
long remainder = a % b; // 5.
```

Yet if you convert only the dividend and leave the divisor signed, bugs appear. When downstream code does not need a wider type, `Integer.divideUnsigned`/`remainderUnsigned` state the contract clearly with fewer chances for casting mistakes.

### 13.3. Converting back from unsigned 32-bit `long` to raw `int`

When a caller supplies a `long` in `0..4294967295`, validate first:

```java
if (value < 0 || value > 0xFFFF_FFFFL) {
    throw new IllegalArgumentException("Outside uint32 range");
}
int bits = (int) value;
```

This snippet belongs in a method with `long value`. `(int) value` after validation produces the right 32 raw bits. Never skip the check if the source can hold negative or above-`uint32` `long`s.

## 14. Unsigned `long` and `BigInteger`: when a true positive number is needed

64-bit unsigned max is `18_446_744_073_709_551_615`, exceeding signed `Long.MAX_VALUE = 9_223_372_036_854_775_807`. Java has no signed primitive wider than `long` to represent the **entire** unsigned `long` range as non-negative.

When business logic needs true non-negative mathematical integers, use `java.math.BigInteger`:

```java
long raw = -1L;

BigInteger unsigned = new BigInteger(
        Long.toUnsignedString(raw));

System.out.println(unsigned);
// 18446744073709551615.
```

**Never use `BigInteger.valueOf(raw)`** if unsigned semantics are intended:

```java
BigInteger wrongForUnsigned = BigInteger.valueOf(-1L);
// -1.
```

Each is valid under its own contract; choose based on the data source.

### 14.1. Converting from a byte array with positive signum

If you have 8 network bytes representing a 64-bit unsigned integer, construct:

```java
byte[] bytes = {
    (byte) 0xFF, (byte) 0xFF, (byte) 0xFF, (byte) 0xFF,
    (byte) 0xFF, (byte) 0xFF, (byte) 0xFF, (byte) 0xFF
};

BigInteger value = new BigInteger(1, bytes);
// 18446744073709551615.
```

In `new BigInteger(signum, magnitude)`, `signum=1` specifies a positive number and `magnitude` holds big-endian magnitude bytes. If the protocol is little-endian, reorder bytes before decoding; do not confuse signedness with endianness.

### 14.2. Comparing and dividing with `BigInteger`

Once both unsigned `long`s are converted to non-negative `BigInteger`s:

```java
BigInteger numerator =
        new BigInteger(Long.toUnsignedString(rawA));
BigInteger denominator =
        new BigInteger(Long.toUnsignedString(rawB));

int order = numerator.compareTo(denominator);
BigInteger[] qr = numerator.divideAndRemainder(denominator);
```

This illustrates `long rawA`/`rawB` with `denominator.signum()!=0`. Results match `Long.compareUnsigned` and `Long.divideUnsigned`/`Long.remainderUnsigned` arithmetically once raw quotients/remainders are interpreted as unsigned.

Use `BigInteger` when **exceeding 64 bits**, performing multi-step non-negative decimal arithmetic, or needing exact non-wrapping arithmetic. Do not replace a simple `Long.compareUnsigned` in a hot path with `BigInteger` unnecessarily.

## 15. Unsigned `byte`/`short` and width conversion

Although the title focuses on `Integer`/`Long`, binary data frequently contains 8- or 16-bit unsigned fields.

### 15.1. Using modern conversion APIs

```java
byte rawByte = (byte) 0xFF;
short rawShort = (short) 0xFFFF;

int unsigned8 = Byte.toUnsignedInt(rawByte);
int unsigned16 = Short.toUnsignedInt(rawShort);

System.out.println(unsigned8);  // 255.
System.out.println(unsigned16); // 65535.
```

These conversion APIs have existed since Java 8. They express intent better than `rawByte & 0xFF` or `rawShort & 0xFFFF` when you are not manipulating bitmasks directly.

### 15.2. `compareUnsigned` for `Byte`/`Short` in newer JDKs

`Byte.compareUnsigned` and `Short.compareUnsigned` arrived **in Java 9**, not Java 8. When Java 8 source compatibility is required, zero-extend to `int` and call `Integer.compare`:

```java
int a = Byte.toUnsignedInt(rawByteA);
int b = Byte.toUnsignedInt(rawByteB);
int order = Integer.compare(a, b);
```

This snippet assumes two declared `byte`s. Because both values lie in `0..255`, signed `int` comparison matches unsigned byte ordering. Distinguishing **which JDK introduced each API** prevents accidental failures when compiling with `--release 8`.

### 15.3. `ByteBuffer` reading raw `int`/`long` bits

A protocol may store 4 unsigned bytes in network order. `ByteBuffer.getInt()` returns a signed `int` with the same bit pattern:

```java
byte[] bytes = {
    (byte) 0xFF, (byte) 0xFF, (byte) 0xFF, (byte) 0xFF
};

int raw = ByteBuffer.wrap(bytes).getInt();
// raw == -1.

long unsigned = Integer.toUnsignedLong(raw);
// 4294967295.
```

`ByteBuffer` defaults to big-endian. If the protocol requires little-endian, call `order(ByteOrder.LITTLE_ENDIAN)`. **Endianness** governs byte order; **unsignedness** governs numeric interpretation once bytes are assembled. These are two orthogonal concerns.

## 16. Shifts and bitwise ops: `>>>` is not general unsigned division

Java has two right-shift operators:

- `>>`: arithmetic right shift, preserving the sign bit.
- `>>>`: logical right shift, inserting 0s into high bits.

Example:

```java
System.out.println(-1 >> 1);   // -1.
System.out.println(-1 >>> 1);  // 2147483647.
```

For 32-bit `-1`, `>>> 1` equals unsigned integer division by 2. That is a special case because the divisor is a power of 2.

### 16.1. When the divisor equals `2^k`

In unsigned arithmetic, dividing by `2^k` matches logical right shift by `k` bits:

```java
int raw = -1;

int q = Integer.divideUnsigned(raw, 8);
int shifted = raw >>> 3;

boolean sameBits = q == shifted; // true.
```

Yet you **cannot** replace dividing by 10 with any bit shift. Never invent bit hacks for general divisors; call `divideUnsigned`.

### 16.2. Remainder with power-of-two divisors

When the divisor is a power of 2 less than `2^w`, unsigned remainder matches keeping low bits:

```java
int raw = -1;
int rem = Integer.remainderUnsigned(raw, 16);

System.out.println(rem);          // 15.
System.out.println(raw & 0x0F);   // 15.
```

When the divisor is not a power of 2, masking like `raw & (divisor-1)` is **not** equivalent to remainder in general. In production code, prefer `Integer.remainderUnsigned`/`Long.remainderUnsigned` for clarity unless benchmarks and special constraints justify bit tricks.

### 16.3. Shift distance has its own rules

Java uses only the lower 5 bits of the shift distance for `int` and the lower 6 bits for `long`. That means `x >>> 32` on an `int` actually shifts by 0 bits, **not** unsigned division by `2^32`. Never accept unvalidated shift counts and expect division/multiplication by arbitrary powers of two.

## 17. Unsigned sorting in Collections and data processing

Default sorting on `Integer` and `Long` uses signed order:

```java
List<Integer> ids = new ArrayList<>(
        List.of(-1, 0, 1, Integer.MIN_VALUE, Integer.MAX_VALUE));

ids.sort(Integer::compareUnsigned);
```

When formatted as unsigned, the order is:

```text
0,1,2147483647,2147483648,4294967295
```

Values with the highest bit set are placed **after** all `0..Integer.MAX_VALUE` values, matching unsigned order.

### 17.1. `Stream.sorted` and comparators

```java
List<String> ordered =
        ids.stream()
                .sorted(Integer::compareUnsigned)
                .map(Integer::toUnsignedString)
                .toList();
```

Requires Java 17+ because `Stream.toList()` arrived in Java 16. On Java 8, use `collect(Collectors.toList())`. `Integer::compareUnsigned` has existed since Java 8, so only the terminal collector differs.

### 17.2. `Arrays.sort(int[])` defaults to signed order

`Arrays.sort(int[])` does not automatically support unsigned semantics. To sort a primitive `int[]` in unsigned order, use an explicit strategy such as converting to `Integer[]` with a comparator, or a tested bit-transform/primitive sort.

Do not write:

```java
int[] ids = {-1, 0, 1};
Arrays.sort(ids);
// Signed result: [-1, 0, 1], not unsigned order.
```

If using `Arrays.compareUnsigned` on arrays, note it arrived in **Java 9** and performs **lexicographical array comparison**, not element sorting.

### 17.3. `TreeSet` and `HashMap` do not share the same notion of order

A `TreeSet<Integer>` with its default comparator uses signed order. For unsigned order:

```java
NavigableSet<Integer> ordered =
        new TreeSet<>(Integer::compareUnsigned);
```

By contrast, `HashMap`/`HashSet` use equality and hashing, with no signed/unsigned key ordering. `Integer.equals` compares bit patterns; raw `-1` is simply one key, while display and sorting order are separate policies.

## 18. Practical application: bucket partitioning with `remainderUnsigned`

When a key has been hashed to an `int` of hash bits, you often want a bucket index in `0..bucketCount-1`.

```java
static int bucketFor(int rawHash, int bucketCount) {
    if (bucketCount <= 0) {
        throw new IllegalArgumentException(
                "bucketCount must be positive");
    }
    return Integer.remainderUnsigned(rawHash, bucketCount);
}
```

Because `bucketCount` is validated as a positive `int`, its unsigned divisor value is identical. The remainder stays in `0..bucketCount-1` and is safe as an array index.

Example:

```java
int rawHash = Integer.MIN_VALUE;
int bucket = Integer.remainderUnsigned(rawHash, 10);
// 8.
```

Comparison:

```text
rawHash                  = -2147483648 (signed)
rawHash % 10              = -8
Math.floorMod(rawHash,10) = 2
U32(rawHash)              = 2147483648
U32(rawHash) % 10         = 8
```

**There is no single "correct modulo"** without knowing whether you are hashing a signed integer or extracting a bucket from unsigned hash bits. For 32-bit raw hashes treated as unsigned, `remainderUnsigned` expresses intent directly.

### 18.1. Do not expect uniform distribution automatically

If hashes are skewed or `bucketCount` does not evenly divide `2^32`, modulo introduces bias. `remainderUnsigned` **only computes the mathematical remainder**—it does not improve hash quality or guarantee uniform distribution.

When partitioning across nodes, also consider hash stability, bucket resizing, consistent hashing, and cluster protocols; unsigned remainder is just one building block.

### 18.2. Beware `Math.abs(hash)`

`Math.abs(Integer.MIN_VALUE)` stays `Integer.MIN_VALUE` because signed `int` cannot hold `2^31` positively. Thus `Math.abs(hash) % bucketCount` can remain negative and trigger out-of-bounds index errors.

For unsigned bits, `Integer.remainderUnsigned(hash,bucketCount)` avoids this trap. If non-negative signed modulo is desired, `Math.floorMod(hash,bucketCount)` has distinct semantics and must not be swapped arbitrarily.

### 18.3. Validate `bucketCount` properly

`bucketCount==0` makes unsigned remainder throw `ArithmeticException`. `bucketCount < 0` is a huge unsigned divisor that makes no sense as a "negative bucket count" for Java arrays. Always validate `bucketCount > 0` before computing indices.

## 19. Protocol boundaries: unsigned is not a new type

A 32-bit file field may be documented as `uint32`, yet in Java code you still declare `int`. **Semantic correctness** depends on every boundary:

1. **Reading bytes:** apply right byte order and bit width.
2. **Comparing:** `Integer.compareUnsigned` or `Long.compareUnsigned`.
3. **Dividing and modulo:** `divideUnsigned`, `remainderUnsigned` respectively.
4. **Displaying:** `toUnsignedString` or proper widening.
5. **Parsing input:** `parseUnsignedInt/Long` with range checking.
6. **Storage/transport:** pick types/formats covering the full range.
7. **Writing tests:** cover sign-bit-set cases and divisor boundaries.

### 19.1. Reading unsigned `long` from 8 bytes

Example:

```java
byte[] payload = {
        (byte) 0xFF, (byte) 0xFF, (byte) 0xFF, (byte) 0xFF,
        (byte) 0xFF, (byte) 0xFF, (byte) 0xFF, (byte) 0xFF
};
long raw = ByteBuffer.wrap(payload).getLong(); // -1L.
String unsignedDecimal = Long.toUnsignedString(raw);
// "18446744073709551615".
```

If an external JSON API parses numbers as JavaScript `Number`, integers above `2^53-1` lose exact representation. For 64-bit unsigned values, consider **serializing decimals as strings** and parsing with 64-bit unsigned or `BigInt`/`BigInteger` support on the receiver.

### 19.2. Signed database `BIGINT` does not fit the full unsigned64 range

A typical SQL signed `BIGINT` column roughly matches signed `long`; it cannot directly store every `uint64` as a positive number. Use a wide enough `DECIMAL`/`NUMERIC` type or store bit patterns/strings under an explicit contract.

Never write `Long.toUnsignedString(raw)` into a signed `BIGINT` expecting the database to widen the range automatically. Nor store raw `-1` in a signed column expecting SQL reports to know it means `2^64-1` without an explicit convention.

### 19.3. Wrapping ID/sequence numbers need protocol-specific logic

Unsigned sequence numbers frequently increment and **wrap from `MAX` to `0`**. `compareUnsigned` provides an **unsigned total order**, not **wrap-around window ordering** for network protocols.

For instance, if a counter just wrapped `unsigned MAX → 0`, asking "is 0 newer than MAX?" depends on the protocol's sequence window, **not** `compareUnsigned(0, -1) > 0` (which is `false` because 0 is numerically less than unsigned MAX). If a protocol defines cyclic ordering, implement modular window logic with explicit distance limits.

### 19.4. Unsigned does not imply encryption or secrecy

Unsigned comparison and division are bit-pattern arithmetic, not security mechanisms. Never use them to build attack-resistant hashes, nor claim unsigned methods run in constant time or conceal values. For security-sensitive algorithms, follow cryptographic providers and specialized audits.

## 20. Common mistakes and fixes

### Mistake 1. Thinking `int` and `long` already have unsigned primitive counterparts

**Wrong:** `uint`/`ulong` are not Java primitives. **Fix:** keep bits in `int`/`long` and use unsigned API helpers for each operation.

### Mistake 2. Using a raw variable's sign to reject bad data

**Wrong:** seeing `raw < 0` and rejecting a `uint32` from the network. **Fix:** check the unsigned protocol spec, use `toUnsignedLong`, or format/compare as unsigned.

### Mistake 3. Using `Integer.compare` instead of `compareUnsigned` for `uint32`

Signed `-1` gets sorted before `1` instead of after. **Fix:** use `Integer.compareUnsigned`.

### Mistake 4. Using `Long.compare` instead of `compareUnsigned` for `uint64`

Negative raw `long`s can represent huge unsigned numbers. **Fix:** use `Long.compareUnsigned`.

### Mistake 5. Relying on `compareUnsigned` returning strictly `-1`/`0`/`1`

Javadoc guarantees negative/0/positive only. **Fix:** test `<0`, `==0`, `>0` rather than exact magnitudes.

### Mistake 6. Using `/` when inputs are truly unsigned

`-1 / 10 = 0`, not `U32(-1) / 10 = 429496729`. **Fix:** `Integer.divideUnsigned` or zero-extend both operands to `long` accurately.

### Mistake 7. Using `%` when inputs are truly unsigned

`-1 % 10 = -1`, whereas unsigned remainder is `5`. **Fix:** `Integer.remainderUnsigned`.

### Mistake 8. Using `Math.floorMod` thinking it is unsigned modulo

Floor mod of a signed negative number does not generally match unsigned bit remainder. **Fix:** use `remainderUnsigned` per protocol spec.

### Mistake 9. Seeing a negative unsigned quotient and treating it as an error

The result is still raw `int`/`long` bits. **Fix:** use `toUnsignedString` when printing or `toUnsignedLong` for `int`.

### Mistake 10. Treating signed-negative divisors as invalid in all cases

An unsigned divisor with its high bit set is a large valid unsigned integer. **Fix:** check only against 0 for division; apply domain limits separately.

### Mistake 11. Forgetting division by 0

`divideUnsigned` and `remainderUnsigned` throw `ArithmeticException`. **Fix:** validate the divisor at caller boundaries.

### Mistake 12. Using `Long.parseLong` for max unsigned `long` decimal

Cannot parse as positive signed `long` because it exceeds `Long.MAX_VALUE`. **Fix:** `Long.parseUnsignedLong` and work with raw bits.

### Mistake 13. Using `Integer.parseInt` for max unsigned `int` decimal

`"4294967295"` exceeds `Integer.MAX_VALUE`. **Fix:** `Integer.parseUnsignedInt`.

### Mistake 14. Using `Integer.toString(raw)`/`Long.toString(raw)` for unsigned decimal

Can print `-1`, violating contract. **Fix:** `toUnsignedString`.

### Mistake 15. Assigning `(long) rawInt` expecting zero extension

Casting sign-extends negative `int`s. **Fix:** `Integer.toUnsignedLong(rawInt)`.

### Mistake 16. Calling `BigInteger.valueOf(rawLong)` expecting unsigned

Preserves signed semantics of `rawLong`. **Fix:** `new BigInteger(Long.toUnsignedString(rawLong))` or magnitude constructor with `signum=1`.

### Mistake 17. Forcing a 64-bit unsigned value above `MAX_VALUE` into signed `long` to print positively

Cannot represent the full range as positive signed `long`. **Fix:** keep raw bits + `toUnsignedString` or use `BigInteger`.

### Mistake 18. Using `Math.abs(Integer.MIN_VALUE)` for bucketing

`Math.abs(Integer.MIN_VALUE)` stays negative. **Fix:** choose `remainderUnsigned` or `floorMod` per data semantics and validate positive divisor.

### Mistake 19. Thinking `>>>` replaces `divideUnsigned` for arbitrary divisors

Logical shift matches unsigned division only for powers of two. **Fix:** use `divideUnsigned` for general divisors.

### Mistake 20. Ignoring shift distance masking

`int >>> 32` does not shift 32 bits mathematically. **Fix:** validate `0..31` for `int` and `0..63` for `long` when shifting.

### Mistake 21. Sorting `Integer`/`Long` by natural order on unsigned data

`Arrays.sort` and default comparators are signed. **Fix:** use an unsigned comparator or positive widened representations.

### Mistake 22. Mixing `int` and `long` and comparing across mismatched widths

A 32-bit pattern can become `long -1` via sign extension instead of `4294967295L`. **Fix:** standardize widths and zero-extend per contract.

### Mistake 23. Ignoring endianness when reading `uint32`/`uint64` from bytes

Byte order and signedness are independent concepts. **Fix:** configure `ByteOrder` first, then handle unsignedness.

### Mistake 24. Serializing `uint64` into JavaScript `Number` without precision checks

Above `2^53-1`, many integers cannot be represented exactly by `Number`. **Fix:** serialize as decimal strings/`BigInt` or a precision-safe schema.

### Mistake 25. Using signed `BIGINT` for the entire 64-bit unsigned range

Cannot store all values as positive. **Fix:** sufficient database numeric precision or raw bit storage with an explicit interpretation layer.

### Mistake 26. Treating `compareUnsigned` as chronological order across sequence wrap

Unsigned total order does not determine recency across wrap-around. **Fix:** protocol-specific window/sequence-wrap algorithm.

### Mistake 27. Performing unsigned addition without an overflow policy

Fixed-width `+`, `-`, `*` wrap around. **Fix:** use wider types/`BigInteger` when wrapping is forbidden, and validate bounds.

### Mistake 28. Writing a comparator by subtracting `x-y`

Subtraction can overflow; sign of difference breaks ordering. **Fix:** use `Integer.compareUnsigned`/`Long.compareUnsigned`.

### Mistake 29. Rejecting negative-printing unsigned remainders on large divisors

Remainder is a raw bit pattern; signed print can be negative while unsigned-valid. **Fix:** `compareUnsigned` and unsigned formatting.

### Mistake 30. Choosing modulo without checking hash quality or `bucketCount`

Mathematical remainder does not guarantee uniformity or cluster balance. **Fix:** design hash functions and partitioning policies separately.

### Mistake 31. Treating unsigned methods as cryptographic primitives

These are arithmetic helpers with no constant-time guarantees. **Fix:** use cryptographic libraries where side-channel safety is required.

### Mistake 32. Generating expected test results with the same API under test

Calling `divideUnsigned` to compute expected values for `divideUnsigned` hides bugs. **Fix:** use an independent oracle like `BigInteger`.

## 21. Boundary testing: cases every test suite should include

| Input | Operation | Correct result / meaning |
| --- | --- | --- |
| `-1, 1` | `Integer.compareUnsigned` | Positive; 4294967295 is greater than 1 |
| `-1L, 1L` | `Long.compareUnsigned` | Positive; 2^64-1 is greater than 1 |
| `Integer.MIN_VALUE, Integer.MAX_VALUE` | `compareUnsigned` | Positive |
| `Long.MIN_VALUE, Long.MAX_VALUE` | `compareUnsigned` | Positive |
| `-1, 10` | `Integer.divideUnsigned` | 429496729, returns positive `int` |
| `-1, 10` | `Integer.remainderUnsigned` | 5 |
| `-1, 1` | `Integer.divideUnsigned` | Raw `-1`, unsigned decimal 4294967295 |
| `-1, -2` | `Integer.divideUnsigned` | 1 |
| `-1, -2` | `Integer.remainderUnsigned` | 1 |
| `Integer.MIN_VALUE, 10` | `Integer.remainderUnsigned` | 8 |
| `-1L, 10L` | `Long.divideUnsigned` | 1844674407370955161 |
| `-1L, 10L` | `Long.remainderUnsigned` | 5 |
| `-1L, 1L` | `Long.divideUnsigned` | Raw `-1L`, unsigned decimal 18446744073709551615 |
| `Long.MIN_VALUE, 3L` | `Long.divideUnsigned` | 3074457345618258602 |
| `Long.MIN_VALUE, 3L` | `Long.remainderUnsigned` | 2 |
| `anyValue, 0` | Divide/remainder unsigned | `ArithmeticException` |
| `"4294967295"` | `parseUnsignedInt` | Raw `-1` |
| `"18446744073709551615"` | `parseUnsignedLong` | Raw `-1L` |
| `"4294967296"` | `parseUnsignedInt` | `NumberFormatException` |
| `"-1"` | `parseUnsignedLong` | `NumberFormatException` |
| `byte 0xFF` | `Byte.toUnsignedInt` | 255 |
| `short 0xFFFF` | `Short.toUnsignedInt` | 65535 |

When comparing large test outputs, convert to **unsigned decimal** via `toUnsignedString` or compare against **`BigInteger`**. Never write signed assertions like `assert q >= 0` when an unsigned quotient can exceed signed max.

## 22. Complete Java 17+ program cross-checked with `BigInteger`

Create **`UnsignedArithmeticDemo.java`**. The program uses only the Java Standard Library and covers:

- Signed and unsigned views of the same bit pattern.
- `Integer.compareUnsigned` and `Long.compareUnsigned`.
- Signed vs. unsigned division and remainder.
- Quotients exceeding signed max when `divisor = 1`.
- `MIN_VALUE` cases and divisors with the sign bit set.
- Logical right shift vs. arithmetic right shift.
- Sorting 5 `int` values in unsigned order.
- Bucket modulo from a raw negative hash.
- Unsigned `Byte`/`Short` conversions.
- Parsing max `uint32`/`uint64` and converting to `BigInteger`.
- Input rejection on unsigned range overflow, minus signs, and divide-by-zero.
- Cross-checking **42 32-bit and 42 64-bit unsigned division/remainder operations** against a `BigInteger` oracle, while also verifying `compareUnsigned` signs against `BigInteger.compareTo` across all 49 pairs per width.

```java
import java.math.*;
import java.util.*;
import java.util.stream.*;
import java.nio.*;

public class UnsignedArithmeticDemo {
    static void check(boolean ok, String label) {
        if (!ok) {
            throw new AssertionError(label);
        }
    }

    // Convert long bit pattern into positive BigInteger as unsigned 64.
    static BigInteger u64(long value) {
        return new BigInteger(Long.toUnsignedString(value));
    }

    static int sign(int value) {
        return Integer.compare(value, 0);
    }

    // Independent mathematical oracle for unsigned 32-bit.
    static int test32() {
        int[] values = {
            0, 1, -1, Integer.MIN_VALUE, Integer.MAX_VALUE,
            -2, 2
        };
        int checks = 0;

        for (int a : values) {
            for (int b : values) {
                BigInteger ua =
                        BigInteger.valueOf(Integer.toUnsignedLong(a));
                BigInteger ub =
                        BigInteger.valueOf(Integer.toUnsignedLong(b));

                check(sign(Integer.compareUnsigned(a, b))
                        == sign(ua.compareTo(ub)), "compare32");

                if (b != 0) {
                    BigInteger[] qr = ua.divideAndRemainder(ub);
                    check(
                        Integer.toUnsignedLong(
                                Integer.divideUnsigned(a, b))
                            == qr[0].longValueExact(),
                        "divide32");
                    check(
                        Integer.toUnsignedLong(
                                Integer.remainderUnsigned(a, b))
                            == qr[1].longValueExact(),
                        "rem32");
                    checks++;
                }
            }
        }
        return checks;
    }

    // Independent mathematical oracle for unsigned 64-bit.
    static int test64() {
        long[] values = {
            0, 1, -1, Long.MIN_VALUE, Long.MAX_VALUE, -2, 2
        };
        int checks = 0;

        for (long a : values) {
            for (long b : values) {
                BigInteger ua = u64(a);
                BigInteger ub = u64(b);

                check(sign(Long.compareUnsigned(a, b))
                        == sign(ua.compareTo(ub)), "compare64");

                if (b != 0) {
                    BigInteger[] qr = ua.divideAndRemainder(ub);
                    check(
                        u64(Long.divideUnsigned(a, b)).equals(qr[0]),
                        "divide64");
                    check(
                        u64(Long.remainderUnsigned(a, b)).equals(qr[1]),
                        "rem64");
                    checks++;
                }
            }
        }
        return checks;
    }

    public static void main(String[] args) {
        int allOnes32 = -1;
        long allOnes64 = -1L;

        System.out.println("signedInt=" + allOnes32);
        System.out.println("unsignedInt="
                + Integer.toUnsignedString(allOnes32));
        System.out.println("unsignedIntAsLong="
                + Integer.toUnsignedLong(allOnes32));

        System.out.println("signedLong=" + allOnes64);
        System.out.println("unsignedLong="
                + Long.toUnsignedString(allOnes64));

        System.out.println("signedCompare32="
                + Integer.compare(allOnes32, 1));
        System.out.println("unsignedCompare32="
                + Integer.compareUnsigned(allOnes32, 1));
        System.out.println("unsignedCompare64="
                + Long.compareUnsigned(allOnes64, 1L));

        System.out.println("intSignedQuotient=" + (allOnes32 / 10));
        System.out.println("intUnsignedQuotient="
                + Integer.toUnsignedString(
                        Integer.divideUnsigned(allOnes32, 10)));

        System.out.println("intSignedRemainder=" + (allOnes32 % 10));
        System.out.println("intUnsignedRemainder="
                + Integer.toUnsignedString(
                        Integer.remainderUnsigned(allOnes32, 10)));

        System.out.println("intUnsignedQuotientBitsWithDivisor1="
                + Integer.divideUnsigned(allOnes32, 1));
        System.out.println("intUnsignedQuotientDecimalWithDivisor1="
                + Integer.toUnsignedString(
                        Integer.divideUnsigned(allOnes32, 1)));

        System.out.println("intUnsignedMaxDivUnsignedMaxMinus1="
                + Integer.divideUnsigned(-1, -2));
        System.out.println("intUnsignedMaxRemUnsignedMaxMinus1="
                + Integer.remainderUnsigned(-1, -2));

        System.out.println("longUnsignedQuotient="
                + Long.toUnsignedString(
                        Long.divideUnsigned(allOnes64, 10L)));
        System.out.println("longUnsignedRemainder="
                + Long.toUnsignedString(
                        Long.remainderUnsigned(allOnes64, 10L)));
        System.out.println("longUnsignedQuotientBitsWithDivisor1="
                + Long.divideUnsigned(allOnes64, 1L));
        System.out.println("longUnsignedQuotientDecimalWithDivisor1="
                + Long.toUnsignedString(
                        Long.divideUnsigned(allOnes64, 1L)));

        System.out.println("intMinUnsigned="
                + Integer.toUnsignedString(Integer.MIN_VALUE));
        System.out.println("longMinUnsigned="
                + Long.toUnsignedString(Long.MIN_VALUE));
        System.out.println("intMinUnsignedDiv3="
                + Integer.toUnsignedString(
                        Integer.divideUnsigned(
                                Integer.MIN_VALUE, 3)));
        System.out.println("longMinUnsignedDiv3="
                + Long.toUnsignedString(
                        Long.divideUnsigned(
                                Long.MIN_VALUE, 3L)));
        System.out.println("longMinUnsignedRem3="
                + Long.toUnsignedString(
                        Long.remainderUnsigned(
                                Long.MIN_VALUE, 3L)));

        System.out.println("unsignedShiftVsSigned="
                + Integer.toUnsignedString(-1 >>> 1)
                + "," + (-1 >> 1));

        int[] ids = {
            -1, 0, 1, Integer.MIN_VALUE, Integer.MAX_VALUE
        };
        List<Integer> sorted = Arrays.stream(ids)
                .boxed()
                .sorted(Integer::compareUnsigned)
                .toList();
        System.out.println("sortedUnsigned="
                + sorted.stream()
                        .map(Integer::toUnsignedString)
                        .collect(Collectors.joining(",")));

        int key = Integer.MIN_VALUE;
        System.out.println("signedBucket=" + (key % 10));
        System.out.println("unsignedBucket="
                + Integer.remainderUnsigned(key, 10));

        System.out.println("unsignedByte="
                + Byte.toUnsignedInt((byte) 0xff));
        System.out.println("unsignedShort="
                + Short.toUnsignedInt((short) 0xffff));

        System.out.println("parsedIntBits="
                + Integer.parseUnsignedInt("4294967295"));
        System.out.println("parsedLongBits="
                + Long.parseUnsignedLong(
                        "18446744073709551615"));
        System.out.println("bigUnsignedLong=" + u64(allOnes64));

        boolean overflowRejected = false;
        boolean negativeRejected = false;
        boolean zeroRejected32 = false;
        boolean zeroRejected64 = false;
        try {
            Integer.parseUnsignedInt("4294967296");
        } catch (NumberFormatException error) {
            overflowRejected = true;
        }
        try {
            Long.parseUnsignedLong("-1");
        } catch (NumberFormatException error) {
            negativeRejected = true;
        }
        try {
            Integer.divideUnsigned(1, 0);
        } catch (ArithmeticException error) {
            zeroRejected32 = true;
        }
        try {
            Long.remainderUnsigned(1L, 0L);
        } catch (ArithmeticException error) {
            zeroRejected64 = true;
        }

        check(overflowRejected && negativeRejected
                && zeroRejected32 && zeroRejected64, "errors");

        System.out.println("intParseOverflowRejected="
                + overflowRejected);
        System.out.println("negativeUnsignedLongRejected="
                + negativeRejected);
        System.out.println("zeroDivisorIntRejected="
                + zeroRejected32);
        System.out.println("zeroDivisorLongRejected="
                + zeroRejected64);

        System.out.println("bigIntegerCrossChecks32=" + test32());
        System.out.println("bigIntegerCrossChecks64=" + test64());
        System.out.println("ALL CHECKS PASSED");
    }
}
```

Compile and run:

```bash
javac UnsignedArithmeticDemo.java
java UnsignedArithmeticDemo
```

**Exact stdout when running on JDK 17+**:

```text
signedInt=-1
unsignedInt=4294967295
unsignedIntAsLong=4294967295
signedLong=-1
unsignedLong=18446744073709551615
signedCompare32=-1
unsignedCompare32=1
unsignedCompare64=1
intSignedQuotient=0
intUnsignedQuotient=429496729
intSignedRemainder=-1
intUnsignedRemainder=5
intUnsignedQuotientBitsWithDivisor1=-1
intUnsignedQuotientDecimalWithDivisor1=4294967295
intUnsignedMaxDivUnsignedMaxMinus1=1
intUnsignedMaxRemUnsignedMaxMinus1=1
longUnsignedQuotient=1844674407370955161
longUnsignedRemainder=5
longUnsignedQuotientBitsWithDivisor1=-1
longUnsignedQuotientDecimalWithDivisor1=18446744073709551615
intMinUnsigned=2147483648
longMinUnsigned=9223372036854775808
intMinUnsignedDiv3=715827882
longMinUnsignedDiv3=3074457345618258602
longMinUnsignedRem3=2
unsignedShiftVsSigned=2147483647,-1
sortedUnsigned=0,1,2147483647,2147483648,4294967295
signedBucket=-8
unsignedBucket=8
unsignedByte=255
unsignedShort=65535
parsedIntBits=-1
parsedLongBits=-1
bigUnsignedLong=18446744073709551615
intParseOverflowRejected=true
negativeUnsignedLongRejected=true
zeroDivisorIntRejected=true
zeroDivisorLongRejected=true
bigIntegerCrossChecks32=42
bigIntegerCrossChecks64=42
ALL CHECKS PASSED
```

### 22.1. Interpreting the comparison group

`signedCompare32=-1` because -1 is less than 1 when signed; `unsignedCompare32=1` and `unsignedCompare64=1` because all-ones bits represent the maximum unsigned value.

### 22.2. Interpreting the division/remainder group

`intUnsignedQuotient=429496729` and `intUnsignedRemainder=5` come from dividing 4,294,967,295 by 10. For `long`, the corresponding results are 1,844,674,407,370,955,161 remainder 5.

When `divisor = 1`, the quotient equals unsigned max, so raw `int`/`long` is -1; the program prints **signed bit pattern** and **unsigned decimal** separately so you see both are right.

### 22.3. Interpreting the sign-bit cases

`intMinUnsigned=2147483648` and `longMinUnsigned=9223372036854775808` sit at the signed/unsigned boundary. Dividing them by 3 with unsigned methods computes quotients and remainders in unsigned arithmetic rather than dividing negative numbers.

### 22.4. Interpreting sorting, bucketing, and parsing

Unsigned sorting places `-1` last because `U32(-1)` is largest. When taking modulo `10` of `Integer.MIN_VALUE`, unsigned remainder is 8 while signed modulo gives -8. Byte `0xFF` becomes 255 and short `0xFFFF` becomes 65535 after zero extension.

Parsing max unsigned decimals returns raw -1, preserving bit patterns. Overflows and minus-sign inputs are rejected with `NumberFormatException`.

### 22.5. Why are there 42 cases per bit width?

The test uses 7 representative bit patterns: `0`, `1`, `-1`, `MIN_VALUE`, `MAX_VALUE`, `-2`, and `2`. In the nested loops, there are 7 dividends and **6 non-zero divisors**, giving **7 * 6 = 42** division/remainder checks per width.

Each result is verified independently against `BigInteger.divideAndRemainder` after converting operands to positive unsigned values. Furthermore, the test checks `compareUnsigned` signs against `BigInteger.compareTo` across **all 7 * 7 = 49 pairs** per width, including `divisor=0` because comparison is unrestricted by zero.

### 22.6. Is `import java.nio.*` needed in the code?

The complete example imports `java.nio.*` to reflect the byte-oriented context; the main class does not instantiate `ByteBuffer`, so that import is optional. Having that unused import does not change behavior. In production code, keep imports minimal per project conventions.

## 23. Practice exercises and answers

**Exercise 1.** Does Java have standard `uint` and `ulong` primitives?

**Answer:** No. Use `int`/`long` to hold raw bit patterns, with static helpers on `Integer`/`Long` for unsigned interpretation where needed.

**Exercise 2.** What sign does `Integer.compareUnsigned(-1,1)` return?

**Answer:** Positive because `U32(-1)=4,294,967,295` is greater than 1.

**Exercise 3.** What sign does `Integer.compare(-1,1)` return?

**Answer:** Negative because this is signed comparison of -1 against 1.

**Exercise 4.** Is `Long.compareUnsigned(Long.MIN_VALUE, Long.MAX_VALUE)` greater than 0?

**Answer:** Yes. `U64(Long.MIN_VALUE)=2^63`, while `Long.MAX_VALUE=2^63-1`.

**Exercise 5.** What unsigned quotient does `Integer.divideUnsigned(-1,10)` give?

**Answer:** `429496729`, remainder `5`.

**Exercise 6.** Why does `Integer.divideUnsigned(-1,1)` print `-1` with `println`?

**Answer:** The return value is still a raw 32-bit `int` `0xFFFFFFFF`, interpreted signed as `-1` and unsigned as `4294967295`. Use `toUnsignedString`.

**Exercise 7.** What does `Integer.remainderUnsigned(-1,10)` return?

**Answer:** `5`, because `4,294,967,295` divided by 10 leaves remainder 5.

**Exercise 8.** Can `Math.floorMod(-1,10)` replace `remainderUnsigned(-1,10)`?

**Answer:** No if the spec requires unsigned bits. `floorMod(-1,10)=9`, whereas the unsigned remainder of `4,294,967,295 mod 10` is `5`.

**Exercise 9.** What is `Integer.MIN_VALUE` interpreted as unsigned?

**Answer:** `2147483648`, which is `2^31`.

**Exercise 10.** What is `Long.MIN_VALUE` interpreted as unsigned?

**Answer:** `9223372036854775808`, which is `2^63`.

**Exercise 11.** What unsigned quotient does `Long.divideUnsigned(-1L,10L)` yield?

**Answer:** `1844674407370955161`, remainder `5`.

**Exercise 12.** Must `Long.divideUnsigned(-1L,1L)` throw an overflow exception because the result exceeds `Long.MAX_VALUE`?

**Answer:** No. It returns raw `long -1L`; the unsigned interpretation of that quotient is `18446744073709551615`.

**Exercise 13.** If the signed divisor is negative like `-2`, can unsigned division proceed?

**Answer:** Yes, because `U32(-2)=4294967294`, which is non-zero and valid. `Integer.divideUnsigned(-1,-2)==1`.

**Exercise 14.** Does unsigned division by 0 return 0?

**Answer:** No; it throws `ArithmeticException`.

**Exercise 15.** What raw signed value does `Integer.parseUnsignedInt("4294967295")` return?

**Answer:** `-1`, sharing the same 32-bit pattern.

**Exercise 16.** What raw signed value does `Long.parseUnsignedLong("18446744073709551615")` return?

**Answer:** `-1L`, sharing the same 64-bit pattern.

**Exercise 17.** Is `Long.parseUnsignedLong("-1")` valid?

**Answer:** No. Decimal strings with a minus sign are rejected; use an unsigned decimal string or an explicit bit-pattern conversion.

**Exercise 18.** Can you write the literal `18446744073709551615L`?

**Answer:** No; it exceeds the signed `long` literal range. Use `Long.parseUnsignedLong` or the matching bit pattern.

**Exercise 19.** For `int raw=-1`, does `long value=(long)raw` equal `U32(raw)`?

**Answer:** No, it sign-extends and returns `-1`. Use `Integer.toUnsignedLong(raw)` to get `4294967295`.

**Exercise 20.** Why does unsigned `long` require `BigInteger` when a true positive number is needed?

**Answer:** `U64` max exceeds `Long.MAX_VALUE`, so `long` only holds raw bits and formats unsigned; `BigInteger` holds the full positive mathematical integer.

**Exercise 21.** Does `BigInteger.valueOf(-1L)` interpret `U64(-1L)`?

**Answer:** No; it returns `-1`. Use `new BigInteger(Long.toUnsignedString(-1L))` to get `18446744073709551615`.

**Exercise 22.** What does `Byte.toUnsignedInt((byte)0xFF)` return?

**Answer:** `255`.

**Exercise 23.** What does `Short.toUnsignedInt((short)0xFFFF)` return?

**Answer:** `65535`.

**Exercise 24.** Is `raw >>> 3` always equivalent to `divideUnsigned(raw,8)` for `int`?

**Answer:** Yes for logical right shift by 3 and unsigned divisor 8 in 32-bit arithmetic; however, `divideUnsigned` cannot generally be replaced by bit shifts when the divisor is not a power of two.

**Exercise 25.** Is `Integer.remainderUnsigned(Integer.MIN_VALUE,10)` equal to 2 or 8?

**Answer:** `8`. `2` is the result of `Math.floorMod(Integer.MIN_VALUE,10)` under signed semantics.

**Exercise 26.** When sorting `List<Integer>` unsigned, which comparator should you pass?

**Answer:** `Integer::compareUnsigned`.

**Exercise 27.** Does `Arrays.sort(int[])` sort unsigned by default?

**Answer:** No. It uses signed integer ordering.

**Exercise 28.** Is turning a negative hash into a bucket index with `Math.abs(hash) % n` always safe?

**Answer:** No, because `Math.abs(Integer.MIN_VALUE)` stays negative. Pick explicit semantics (`Math.floorMod` or `remainderUnsigned`) per data meaning and validate `n>0`.

**Exercise 29.** Can `uint64` values larger than `2^53` always pass accurately through JavaScript JSON numbers?

**Answer:** No. Unless the receiver supports `BigInt`/exact decimals, prefer sending unsigned decimal strings with an explicit schema.

**Exercise 30.** Does `compareUnsigned` know which sequence number is "newer" after wrap-around?

**Answer:** No. It is an unsigned total order, not a modular recency algorithm for wrapped sequences.

**Exercise 31.** If a 32-bit unsigned addition exceeds `MAX`, is an overflow exception thrown by default?

**Answer:** Java primitive addition operates at fixed width and wraps bits; if wrapping is forbidden, use a wider type and check bounds.

**Exercise 32.** With `U32(1)` and `U32(-1)`, what does dividing `1` by `-1` with `divideUnsigned` return?

**Answer:** Quotient `0`, remainder `1`, because the unsigned divisor exceeds the dividend.

**Exercise 33.** Why is `BigInteger` a good oracle for testing 64-bit `divideUnsigned`?

**Answer:** It represents the entire 64-bit unsigned range positively and performs mathematical division/remainder without 64-bit signed wrapping.

**Exercise 34.** Does `Integer.compareUnsigned(x,y)` require converting `x` and `y` to `long` first?

**Answer:** No; it accepts `int` bit patterns directly and performs unsigned comparison per contract.

**Exercise 35.** Should you check `remainder >= 0` to validate every valid `remainderUnsigned` result?

**Answer:** Not for large unsigned divisors. Check `Integer.compareUnsigned(remainder,divisor) < 0` or the `Long` equivalent.

## 24. Production checklist for handling unsigned integers

- [ ] Is the **bit width** explicitly identified (`uint8`/`uint16`/`uint32`/`uint64`) rather than inferred from another Java type?
- [ ] Are bit patterns clearly distinguished from the signed decimal Java prints?
- [ ] Can unsigned `int` fields carry negative raw `int`s without being rejected merely because `raw < 0`?
- [ ] Can unsigned `long` fields carry negative raw `long`s without forcing everything into positive `long`?
- [ ] For unsigned `int` ordering, is `Integer.compareUnsigned` used?
- [ ] For unsigned `long` ordering, is `Long.compareUnsigned` used?
- [ ] Are comparison signs checked (`<0`, `==0`, `>0`) rather than relying on exact `-1`/`1` magnitudes?
- [ ] For unsigned `int` division, is `Integer.divideUnsigned` used or are both operands properly zero-extended to `long`?
- [ ] For unsigned `long` division, is `Long.divideUnsigned` used?
- [ ] For unsigned `int` modulo, is `Integer.remainderUnsigned` used?
- [ ] For unsigned `long` modulo, is `Long.remainderUnsigned` used?
- [ ] Is `Math.floorMod` avoided in place of unsigned remainder when the protocol has no signed meaning?
- [ ] When divisors come from input, are zero divisors handled and domain/`bucketCount` bounds validated?
- [ ] Are signed-negative divisors allowed when unsigned data permits those bit values?
- [ ] Is it understood that quotients/remainders remain `int`/`long` bits and may print negative as signed?
- [ ] When printing/serializing unsigned values, are `Integer.toUnsignedString` or `Long.toUnsignedString` used?
- [ ] When parsing unsigned decimals, are `parseUnsignedInt` or `parseUnsignedLong` used with `NumberFormatException` handled?
- [ ] Are inputs exceeding `2^32-1` or `2^64-1` tested and never silently truncated?
- [ ] When widening unsigned `int` to `long`, is `Integer.toUnsignedLong` used instead of sign-extending casts?
- [ ] When full-range positive unsigned `long` arithmetic is needed, is `BigInteger` properly constructed?
- [ ] Is `BigInteger.valueOf(rawLong)` avoided as an unsigned converter?
- [ ] When reading bytes, are both byte order (endianness) and width set correctly?
- [ ] Do sort, min/max, compare, and bucketing share one consistent unsigned convention?
- [ ] Is the `Math.abs(MIN_VALUE)` trap avoided when computing buckets?
- [ ] Are `divideUnsigned` calls never arbitrarily replaced by logical shifts or signed division?
- [ ] When using shifts, are shift distances validated against bit width?
- [ ] Is it understood that primitive add/subtract/multiply lack overflow exceptions, using wider types/`BigInteger` when wrapping is forbidden?
- [ ] If unsigned sequence numbers wrap, is a dedicated modular protocol algorithm used instead of unsigned total order?
- [ ] For JSON/JavaScript, is precision handled for `uint64` values exceeding the safe integer range?
- [ ] For databases, has it been verified whether signed `BIGINT` covers the full data range?
- [ ] Do tests cover `0`, `1`, `-1`, `MIN_VALUE`, `MAX_VALUE`, divisor `0`, and divisors with the sign bit set?
- [ ] Do tests use an independent `BigInteger` oracle rather than generating expected values with the same method under test?
- [ ] Are Java 8 APIs distinguished from Java 9+ additions (e.g. `Byte.compareUnsigned`)?
- [ ] Are unsigned helpers never treated as cryptographic/security primitives?
- [ ] Do code comments/Javadoc clearly state when an `int`/`long` field holds an unsigned protocol value?

## 25. Still-applicable official references

1. [Oracle Java SE 26 — Integer: `compareUnsigned`, `divideUnsigned`, `remainderUnsigned`, `parseUnsignedInt`, `toUnsignedString`, `toUnsignedLong`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Integer.html)
2. [Oracle Java SE 26 — Long: `compareUnsigned`, `divideUnsigned`, `remainderUnsigned`, `parseUnsignedLong`, `toUnsignedString`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Long.html)
3. [Oracle Java SE 26 — BigInteger: arbitrary-precision integers and `divideAndRemainder`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/math/BigInteger.html)
4. [Oracle Java SE 26 — Byte: `toUnsignedInt`, `toUnsignedLong`, and `compareUnsigned` since Java 9](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Byte.html)
5. [Oracle Java SE 26 — Short: `toUnsignedInt` and `compareUnsigned` since Java 9](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Short.html)
6. [Oracle Java SE 26 — ByteBuffer: `getInt`/`getLong` and byte order](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/ByteBuffer.html)
7. [Oracle Java SE 26 — Math: `floorMod` and how it differs from unsigned remainder](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Math.html)
8. [Oracle Java SE 26 — Arrays: `compareUnsigned` for arrays since Java 9, distinct from signed sort](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Arrays.html)
9. [Java Language Specification — §15.17: Multiplicative Operators (`/` and `%`) and §15.19: Shift Operators](https://docs.oracle.com/javase/specs/jls/se26/html/jls-15.html#jls-15.17)
10. [Oracle Java SE 26 — Comparator: ordering relations when passing `Integer::compareUnsigned` or `Long::compareUnsigned`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Comparator.html)

**Takeaway:** `compareUnsigned` compares by the **unsigned value of the bits**; `divideUnsigned` and `remainderUnsigned` return quotients and remainders under that same interpretation. They **do not create new unsigned primitives**: every result remains an `int` or `long`. Whenever the sign bit is set, ordinary `<`, `/`, `%` operators and signed decimal formatting diverge from unsigned semantics. For a correct program, keep one consistent interpretation across **reading data → processing → comparing/dividing/modulo → outputting data**, and verify boundaries with `BigInteger` where needed.
