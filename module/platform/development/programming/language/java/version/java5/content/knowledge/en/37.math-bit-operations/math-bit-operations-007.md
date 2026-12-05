# Hexadecimal Floating-Point Literals and Exact Binary Representation

## 1. Why Does Java Have Hexadecimal Floating-Point Literals?

Ordinary floating-point literals in Java are usually written in base ten, such as `0.5`, `3.25`, or `0.1`. However, `float` and `double` are stored according to the IEEE 754 binary floating-point standard. Some decimal values cannot be represented exactly with a finite number of binary bits, even though they look concise in source code.

Java 5 added hexadecimal floating-point literals. This syntax writes the significand directly in base 16 and the exponent as a power of base 2. It is useful when needing to express a specific binary value, read output produced by `Float.toHexString()` or `Double.toHexString()`, and test representation boundaries.

This lesson focuses on literal syntax, how values are calculated, the relationship to IEEE 754, and how to inspect the actually stored value. This knowledge still applies in modern Java; examples keep Java 5-compatible syntax and do not use numeric syntax added in later versions.

After this lesson, you can:

- Read literal syntax of the form `0x...p...`.
- Distinguish the base-16 significand from the base-2 exponent.
- Compute the value from hex digits and the exponent.
- Distinguish default double literals from literals with a float suffix.
- Understand why a hex literal has an exact binary value yet can still be an approximation of a decimal fraction.
- Use `toHexString()` to inspect float/double values.
- Distinguish value notation from IEEE 754 bit patterns.
- Recognize precision, subnormal, signed zero, infinity, and NaN.
- Choose BigDecimal when business logic requires exact decimal numbers.

## 2. Structure of a Hexadecimal Floating-Point Literal

A hexadecimal floating-point literal has the general form:

~~~text
0x significand p exponent [f | F | d | D]
~~~

Where:

- `0x` or `0X` indicates the significand is written in base 16.
- The significand consists of hex digits, optionally with a dot separating the integer and fractional parts.
- `p` or `P` begins the exponent.
- The exponent is an integer written in base 10, representing a power of 2.
- Suffix `f` or `F` selects type float; `d` or `D` selects type double.
- Without a suffix, the literal has type double.

Example:

~~~java
double a = 0x1.8p1;
double b = 0x1.0p-1;
float c = 0x1.8p1f;
double d = 0xAp-1;
~~~

The values are 3.0, 0.5, 3.0f, and 5.0 respectively. The letter `p` is mandatory in a hexadecimal floating-point literal; `0x1.8` on its own is not a valid floating-point literal.

Do not confuse `p` with `e` in decimal literals. In hex literals, the exponent is always a power of base 2, not base 16.

## 3. Computing the Value of a Hex Literal

The base-16 significand is converted to a numeric value and then multiplied by 2 raised to the exponent.

Example `0x1.8p1`:

- Significand `0x1.8` = 1 + 8/16 = 1.5.
- Exponent `p1` means multiplying by 2^1 = 2.
- Final value is 1.5 × 2 = 3.0.

Example `0x1.Ap2`:

- Significand `0x1.A` = 1 + 10/16 = 1.625.
- Exponent `p2` means multiplying by 4.
- Final value is 6.5.

~~~java
double x = 0x1.8p1;
double y = 0x1.Ap2;
double z = 0xAp-1;

System.out.println(x); // 3.0
System.out.println(y); // 6.5
System.out.println(z); // 5.0
~~~

Each hex digit after the dot contributes four binary bits. For instance, hex digit 8 corresponds to binary 1000, so the fractional part .8 in base 16 is .1000 in base 2, equal to 1/2.

## 4. Exponent p Is a Power of Base 2

In a base-16 literal, the exponent following `p` is written in decimal digits but represents a power of 2.

| Literal | Meaning | Value |
| --- | --- | --- |
| `0x1p0` | 1 × 2^0 | 1.0 |
| `0x1p1` | 1 × 2^1 | 2.0 |
| `0x1p4` | 1 × 2^4 | 16.0 |
| `0x1p-1` | 1 × 2^-1 | 0.5 |
| `0x1p-4` | 1 × 2^-4 | 0.0625 |
| `0x1.8p1` | 1.5 × 2^1 | 3.0 |

The digits after p are not a base-16 exponent. For example, `0x1p10` equals 1024 because 2^10 = 1024; not 16^10.

Using a negative exponent to represent fractional parts is very natural. For example, `0x1p-10` equals 1/1024. Powers of 2 have finite binary representations, so this is exact if the value lies within the target type's range.

## 5. Why Must p Be Present in a Hex Literal?

Java requires the exponent to start with `p` or `P` to distinguish hexadecimal floating-point literals from hexadecimal integer literals.

~~~java
int integerValue = 0x18;
double floatingValue = 0x1.8p1;

// Literal hex floating-point cần p exponent:
double half = 0x1p-1;
~~~

`0x18` is a base-16 integer equal to 24. `0x1.8p1` is a base-16 floating-point number equal to 3.0. Suffixes `f` or `d` cannot replace the p exponent.

Nor can `e` be used instead of `p`. In base 16, the letter e is a valid hex digit with value 14; it does not begin an exponent. Writing the exponent with p keeps syntax unambiguous and avoids confusion with decimal literals.

## 6. float and double Suffixes

A hexadecimal floating-point literal without a suffix has type `double`. Suffix `f` or `F` gives the literal type `float`; suffix `d` or `D` indicates `double`.

~~~java
double doubleValue = 0x1.8p1;
float floatValue = 0x1.8p1f;

// Không thể gán literal double cho float nếu không ép kiểu:
// float invalid = 0x1.8p1;

float explicitCast = (float) 0x1.8p1;
~~~

Use the float suffix when you want the compiler to convert the literal directly to binary32. Writing a double literal and then casting to float converts the value from double to float; for some values the final result may be the same, but a literal with suffix f clearly expresses the target type from the start.

In the simple example 3.0, both float and double represent it exactly. When a significand has more bits than float's precision, choosing the target type affects rounding.

## 7. Finite Binary Values Can Be Written Exactly in Hex

A decimal number has a finite binary representation when, after reducing the fraction, the denominator contains only powers of 2. For example, 1/2, 1/4, 3/8, and 5/16 have finite binary representations.

| Value | Hex Literal | Reason |
| --- | --- | --- |
| 0.5 | `0x1p-1` | 2^-1 |
| 0.25 | `0x1p-2` | 2^-2 |
| 0.375 | `0x1.8p-2` | 1.5 × 2^-2 |
| 0.3125 | `0x1.4p-2` | 1.25 × 2^-2 |
| 3.125 | `0x1.9p1` | 1.5625 × 2 |

~~~java
double half = 0x1p-1;
double quarter = 0x1p-2;
double threeEighths = 0x1.8p-2;

System.out.println(half);           // 0.5
System.out.println(quarter);        // 0.25
System.out.println(threeEighths);   // 0.375
~~~

A hex literal directly expresses a finite binary value. However, that does not mean every decimal fraction can be represented exactly. For instance, 1/10 has a factor of 5 in the denominator, so its binary expansion repeats indefinitely.

## 8. Decimal Fraction 0.1 Has No Finite Binary Representation

Decimal 0.1 equals 1/10. The denominator 10 has a factor of 5, so its binary expansion repeats infinitely. When assigning literal `0.1` to double, Java stores the nearest representable binary64 value, rather than the exact fraction 1/10.

~~~java
double decimalLiteral = 0.1;
double hexadecimalLiteral = 0x1.999999999999ap-4;

System.out.println(decimalLiteral == hexadecimalLiteral); // true
System.out.println(Double.toHexString(decimalLiteral));
// 0x1.999999999999ap-4
~~~

The hex literal in the example represents the exact double value chosen to approximate 0.1. It does not turn that value into the exact decimal fraction 1/10.

If exact storage of decimal 0.1 is needed, use `new BigDecimal("0.1")`. Do not use hex float or double instead of BigDecimal in currency calculations or data where the contract requires exact decimal.

## 9. Hex Literals May Still Require Rounding When Converted to float or double

The mathematical value described by the significand and exponent may contain more significant bits than the target type can hold. In that case, Java converts the literal value to the nearest float/double value according to the IEEE 754 round-to-nearest, ties-to-even rule.

- float binary32 has 24 bits of precision (including the leading 1 bit of a normal number).
- double binary64 has 53 bits of precision.
- Bits exceeding the target type's precision may be rounded or discarded according to standard rules.

The following example creates the exact midpoint between two adjacent float values around 1.0:

~~~java
float midpoint = 0x1.000001p0f;
float one = 1.0f;

System.out.println(Float.toHexString(midpoint)); // 0x1.0p0
System.out.println(midpoint == one);             // true
~~~

The literal's mathematical value lies halfway between 1.0f and the next float. The ties-to-even rule selects 1.0f in this case. Therefore, hex syntax clarifies the source value but does not eliminate conversion rules to the target type's precision.

## 10. Precision of float and double

| Type | Standard | Total Bits | Precision Bits for Significand | Exponent |
| --- | --- | ---: | ---: | ---: |
| `float` | IEEE 754 binary32 | 32 | 24 | 8 bits |
| `double` | IEEE 754 binary64 | 64 | 53 | 11 bits |

For normal numbers, the leading 1 bit of the significand is implicit and is not stored in the fraction field. Thus float has 23 fraction bits with 24 bits of precision; double has 52 fraction bits with 53 bits of precision.

Each hex digit corresponds to four bits. This is why hex notation is very convenient for reading binary significands: a group of four bits is represented by a single digit 0–9 or A–F.

Do not interpret "exact hex literal" as "every bit written in the literal is preserved regardless of target type". Type float has fewer precision bits than double; if a literal contains more bits, the float result can differ from the double result.

## 11. Normalized Form and Exponents

A finite normal binary number typically has the form:

~~~text
1.xxxxx(binary) × 2^exponent
~~~

In hex notation, the significand has the form `0x1.xxxxxpE`. For example, `0x1.8p1` corresponds to `1.1(binary) × 2^1`, which is 3.0.

For normal numbers, the significand is adjusted so the first bit is non-zero. The exponent is adjusted accordingly so the value does not change. Normalization maximizes the use of available precision in the float/double format.

Very small numbers can fall into the subnormal region, where there is no implicit leading 1 bit. There, relative precision gradually decreases as values approach zero, while the format can still represent steps closer to zero.

## 12. Subnormal Numbers and Lower Bounds

IEEE 754 supports subnormal numbers to fill the gap between zero and the smallest positive normal number. For subnormals, the exponent field is zero and the significand has no implicit leading 1 bit.

Important boundary values:

| Type | Smallest Positive Normal | Smallest Positive Subnormal |
| --- | --- | --- |
| float | `0x1.0p-126f` | `0x1.0p-149f` |
| double | `0x1.0p-1022` | `0x1.0p-1074` |

~~~java
float minFloatSubnormal = 0x1.0p-149f;
float minFloatNormal = 0x1.0p-126f;

double minDoubleSubnormal = 0x1.0p-1074;
double minDoubleNormal = 0x1.0p-1022;

System.out.println(minFloatSubnormal == Float.MIN_VALUE); // true
System.out.println(minDoubleSubnormal == Double.MIN_VALUE); // true
~~~

`Float.MIN_VALUE` and `Double.MIN_VALUE` are the smallest non-zero positive values, i.e., the smallest subnormals; they are not the smallest positive normal numbers. Distinguish this when analyzing underflow and precision near zero.

## 13. Upper Bounds and Largest Finite Values

The largest finite value of each type can also be written with a hex literal:

~~~java
float largestFloat = 0x1.fffffep127f;
double largestDouble = 0x1.fffffffffffffp1023;

System.out.println(largestFloat == Float.MAX_VALUE);   // true
System.out.println(largestDouble == Double.MAX_VALUE); // true
~~~

The trailing f digits in the significand indicate that the fraction bits are all 1s. The largest exponent reserved for finite numbers is the exponent immediately below the exponent code reserved for infinity/NaN.

Do not use out-of-range literals to simulate boundary values in business code. Using constants `Float.MAX_VALUE`, `Double.MAX_VALUE`, `Float.MIN_VALUE`, and `Double.MIN_VALUE` makes intent clear and avoids unrepresentable-literal errors.

## 14. Zero, Signed Zero, Infinity, and NaN

IEEE 754 has special values:

- Positive zero and negative zero compare equal with the `==` operator, but differ in the sign bit.
- Positive infinity and negative infinity represent results exceeding the finite range or special operations.
- NaN represents non-number results, such as 0.0/0.0.

Do not write NaN or Infinity as hex literals. Use constants such as `Double.NaN`, `Double.POSITIVE_INFINITY`, `Double.NEGATIVE_INFINITY`, or the corresponding Float constants.

~~~java
double positiveZero = 0x0.0p0;
double negativeZero = -0x0.0p0;

System.out.println(positiveZero == negativeZero); // true
System.out.println(
        Double.doubleToRawLongBits(positiveZero)
        == Double.doubleToRawLongBits(negativeZero)); // false
~~~

If checking for NaN, use `Double.isNaN(value)` or `Float.isNaN(value)`. Do not check NaN with `value == Double.NaN` because NaN does not equal itself under IEEE 754 rules.

## 15. Reading Values with Float.toHexString and Double.toHexString

`Float.toHexString(value)` and `Double.toHexString(value)` produce a string representing the float/double value in hex floating-point notation. This is a convenient way to observe the exact binary value stored.

~~~java
double d = 0.1;
float f = 0.1f;

System.out.println(Double.toHexString(d));
// 0x1.999999999999ap-4

System.out.println(Float.toHexString(f));
// 0x1.99999ap-4
~~~

Float and double produce different results because binary32 has lower precision than binary64. Both hex strings describe the value rounded into each respective type.

These methods are very useful when writing tests for floating-point constants, investigating differences between two platforms, or recording exact values in technical reports. They are not decimal formatting tools for end users.

## 16. Parsing Hex Floating-Point Strings

`Double.parseDouble()` and `Float.parseFloat()` accept hexadecimal floating-point strings according to Java syntax. This is useful when reading values written by `toHexString()` or receiving technical configurations intentionally expressed in binary.

~~~java
String encoded = "0x1.8p1";

double parsedDouble = Double.parseDouble(encoded);
float parsedFloat = Float.parseFloat(encoded);

System.out.println(parsedDouble); // 3.0
System.out.println(parsedFloat);  // 3.0
~~~

When parsed into float, the value is converted to binary32 precision; parsing into double uses binary64. If the string has more significant bits than the target type, the result is rounded according to the corresponding conversion rule.

Do not use floating-point parsers to replace business validation. If input must be a decimal number per locale, handle decimal separators and locale rules separately; hex floating-point syntax is a technical syntax, not a user-friendly input format.

## 17. Round-Trip: Writing Hex and Reading Back the Same Value

For finite float/double values, you can use `toHexString()` to generate a hex representation and `parseDouble()` or `parseFloat()` to read it back. The parsed result preserves the same floating-point value.

~~~java
double original = 0.1;
String encoded = Double.toHexString(original);
double restored = Double.parseDouble(encoded);

System.out.println(encoded);
System.out.println(
        Double.doubleToLongBits(original)
        == Double.doubleToLongBits(restored)); // true
~~~

This round-trip is useful for testing and diagnostics because the hex string describes the exact stored binary value. For data requiring long-term storage or exchange over a protocol, still define encoding, format version, and NaN/infinity handling.

Do not confuse a float/double round-trip with recovering an ideal decimal fraction. If the original value was the double closest to 0.1, the round-trip returns that same double, not turning it into the exact fraction 1/10.

## 18. Hex Value Notation Differs from IEEE 754 Bit Patterns

Two representations often appear together during debugging:

1. Hex floating-point notation, e.g., `0x1.999999999999ap-4`, describes a numeric value.
2. Hex bit pattern, e.g., `3fb999999999999a`, describes the 64 storage bits of a double.

They are related but do not share the same syntax or meaning. Floating-point notation has a significand and exponent; a bit pattern is the sequence of sign, exponent field, and fraction field bits.

~~~java
double value = 0.1;

String hexadecimalValue = Double.toHexString(value);
long bits = Double.doubleToLongBits(value);
String bitPattern = Long.toHexString(bits);

System.out.println(hexadecimalValue);
// 0x1.999999999999ap-4

System.out.println(bitPattern);
// 3fb999999999999a
~~~

Use toHexString when reading the numeric value in base 16. Use doubleToLongBits or doubleToRawLongBits when analyzing IEEE 754 bits. Do not interpret a bit-pattern string as a hex floating-point literal.

## 19. APIs Converting Between Values and Bit Patterns

Java provides corresponding methods for float and double:

| Type | Value to Bit Pattern | Bit Pattern to Value |
| --- | --- | --- |
| float | `Float.floatToIntBits(value)` | `Float.intBitsToFloat(bits)` |
| float preserving NaN payload | `Float.floatToRawIntBits(value)` | `Float.intBitsToFloat(bits)` |
| double | `Double.doubleToLongBits(value)` | `Double.longBitsToDouble(bits)` |
| double preserving NaN payload | `Double.doubleToRawLongBits(value)` | `Double.longBitsToDouble(bits)` |

`floatToIntBits()` and `doubleToLongBits()` normalize NaNs to a canonical NaN pattern. Methods with Raw keep the existing NaN bit pattern, including payload if provided by the runtime.

~~~java
double value = 0.1;

long bits = Double.doubleToLongBits(value);
double restored = Double.longBitsToDouble(bits);

System.out.println(
        Double.doubleToLongBits(value)
        == Double.doubleToLongBits(restored)); // true
~~~

For finite numbers and infinity, the Bits and RawBits methods return the same bit pattern. The notable difference is NaN, because IEEE 754 allows many different NaN bit patterns.

## 20. Reading Sign, Exponent, and Fraction Conceptually

An IEEE 754 bit pattern is divided into three fields:

| Field | Role |
| --- | --- |
| Sign | Positive or negative sign |
| Exponent | Biased encoded exponent |
| Fraction | Significand bits; normal numbers have an implicit leading 1 bit |

For binary32, the fields have widths of 1, 8, and 23 bits respectively. For binary64, they have widths of 1, 11, and 52 bits.

The numeric value is reconstructed from the three fields according to IEEE 754 rules. For normal numbers, the significand has an implicit 1 bit. For subnormals, the exponent field is zero and there is no implicit 1 bit. Exponent fields of all 1 bits represent infinity or NaN depending on the fraction.

When deep bit-pattern analysis is needed, use masking and bit-shifting on the result of floatToIntBits/doubleToLongBits. Write the required unsigned/bitwise operations explicitly and check for sign extension when widening int to long. For reading the numeric value, toHexString is usually easier to understand than manually decoding bit fields.

## 21. Signed Zero and Bit Patterns

Positive zero and negative zero compare equal using `==` but have different sign bits. This can affect division and certain math functions.

~~~java
double positiveZero = 0.0;
double negativeZero = -0.0;

long positiveBits = Double.doubleToRawLongBits(positiveZero);
long negativeBits = Double.doubleToRawLongBits(negativeZero);

System.out.println(positiveZero == negativeZero); // true
System.out.println(Long.toHexString(positiveBits)); // 0
System.out.println(Long.toHexString(negativeBits)); // 8000000000000000
~~~

The example shows that numerical comparison is insufficient to determine the bit pattern. If zero's sign is meaningful to the algorithm, inspect raw bits or use appropriate operations/functions.

Do not arbitrarily normalize all -0.0 to +0.0 if implementing a numerical algorithm that must comply with IEEE 754. Conversely, in business display logic, a unified formatting policy may be needed to avoid showing users "-0.00" when the domain wants "0.00".

## 22. NaN and Raw Bit Patterns

NaN can have many different bit patterns. `doubleToLongBits()` maps NaN to a canonical pattern; `doubleToRawLongBits()` preserves the original bit pattern if the runtime still preserves it.

~~~java
double notANumber = Double.NaN;

long canonical = Double.doubleToLongBits(notANumber);
long raw = Double.doubleToRawLongBits(notANumber);

System.out.println(Long.toHexString(canonical));
System.out.println(Long.toHexString(raw));
~~~

Do not rely on NaN payloads to store application data without a clear contract across runtime, compiler, and interchange systems. Many operations may produce or transform NaN in ways that do not preserve the payload as expected.

For business logic, checking `Double.isNaN()` or `Float.isNaN()` is usually sufficient. Raw bit inspection is for diagnostics, low-level testing, or handling binary formats with explicit specifications.

## 23. Reading Bit Patterns from Base-16 Integer Literals

A bit pattern is often written in source code as a base-16 integer literal, then converted to float/double via the corresponding method. This is a different operation from writing a hexadecimal floating-point literal.

~~~java
long doubleBits = 0x3fb999999999999aL;
double value = Double.longBitsToDouble(doubleBits);

int floatBits = 0x3dcccccd;
float floatValue = Float.intBitsToFloat(floatBits);

System.out.println(Double.toHexString(value));
// 0x1.999999999999ap-4

System.out.println(Float.toHexString(floatValue));
// 0x1.99999ap-4
~~~

`0x3fb999999999999aL` is a long integer literal containing a bit pattern. `0x1.999999999999ap-4` is a hex floating-point literal describing a double value. They are related via IEEE 754 decoding but are not interchangeable.

When using bit patterns in code, use the correct type width: int for binary32, long for binary64. The L suffix gives the integer literal type long and keeps all 64 bits.

## 24. Math.PI and Engineering Constants Can Be Inspected in Hex

A mathematical constant like pi has no exact finite binary representation. Math.PI is the closest double value in binary64. Its hex representation can be observed:

~~~java
double piLiteral = 0x1.921fb54442d18p1;

System.out.println(piLiteral == Math.PI); // true
System.out.println(Double.toHexString(Math.PI));
// 0x1.921fb54442d18p1
~~~

The hex literal here does not make pi infinitely exact. It records the exact double value chosen to approximate pi. This notation is useful when verifying an engineering constant or reproducing a known binary64 value.

For business constants or scientific formulas, documenting the source and acceptable tolerance remains important. A hex literal is easier to inspect bitwise but can be much harder to read for maintainers unfamiliar with this notation.

## 25. When Should Hex Literals Be Used?

Hex literals are useful when:

- Needing to express a specific binary float/double value in tests.
- Wanting to record a value generated by `Float.toHexString()` or `Double.toHexString()`.
- Testing precision boundaries, rounding, or subnormals.
- Writing regression tests for floating-point algorithms.
- Reading IEEE 754 examples or comparing numeric patterns across runtimes.

Hex literals are not needed when:

- The value is a simple constant, easy to understand in decimal form.
- Readers need to understand business meaning rather than bit patterns.
- Data is currency or decimal requiring base-10 exactness.
- The goal is displaying numbers per locale.

Use the clearest notation for the goal. For most application formulas, decimal literals are easy to read; for tests of specific binary representations, hex literals can be more accurate and transparent.

## 26. Hex Floats Do Not Replace BigDecimal

A hex floating-point literal still creates a float or double, i.e., a binary floating-point number. It is not a way to store exact decimals.

~~~java
double binaryValue = 0.1;
double sameBinaryValue = 0x1.999999999999ap-4;

BigDecimal decimalValue = new BigDecimal("0.1");

System.out.println(binaryValue == sameBinaryValue); // true
System.out.println(decimalValue);                   // 0.1
~~~

The two double variables have the same binary64 value closest to 1/10. BigDecimal from a string represents the decimal number 0.1 exactly.

When working with money, taxes, or decimal quantities with scale rules, use BigDecimal and an explicit rounding policy. Hex literals only help represent a binary value accurately; they do not eliminate the inherent error when representing 1/10 in binary floating point.

## 27. Common Mistakes

| Mistake | Why It Is Wrong | Correct Understanding |
| --- | --- | --- |
| Thinking exponent p is a power of base 16 | Misreads the literal value | p always denotes a power of base 2 |
| Omitting p from a hex literal | Literal is not valid floating-point syntax | Hex floats require a p/P exponent |
| Forgetting suffix f when assigning literal to float | Literal defaults to type double | Use f/F or an intentional cast |
| Thinking a hex literal always preserves all significand bits | Target type has finite precision | Value may be rounded when converting to float/double |
| Thinking 0x1.999...p-4 is the exact fraction 0.1 | It is the closest binary64 value to 0.1 | Use BigDecimal from String if exact decimal is needed |
| Confusing toHexString with bit patterns | One describes value, the other describes bits | Use the right API for the purpose |
| Thinking Float.MIN_VALUE is the smallest normal | MIN_VALUE is the smallest positive subnormal | Distinguish normal and subnormal |
| Comparing NaN with == | NaN does not equal itself | Use isNaN |
| Ignoring signed zero | +0.0 and -0.0 have different sign bits | Use raw bits if zero's sign matters |
| Using doubleToLongBits to preserve NaN payload | The method canonicalizes NaN | Use doubleToRawLongBits when raw pattern is truly needed |
| Using floating-point literals to restore raw bits | The two syntaxes have different meanings | Use longBitsToDouble/intBitsToFloat |
| Using hex float as a user display format | Hard to read and not locale-aware | Use an appropriate decimal formatter |

## 28. Practice Exercises

A numerical library needs to test binary64 and binary32 constants while distinguishing stored values from how they are written in source code.

**Questions:**

1. Compute the value of `0x1.8p1`.
2. What value does the literal `0x1p-4` represent?
3. Why is `0x1.8` not a complete hex floating-point literal?
4. Is the type of `0x1.8p1` float or double?
5. Write the float literal corresponding to the value 3.0.
6. Why does `0.1` have no finite binary representation?
7. Is `0x1.999999999999ap-4` the exact fraction 1/10?
8. How many precision bits does float have, and how many does double have?
9. Why is `0x1.000001p0f` rounded to 1.0f?
10. What do `Float.MIN_VALUE` and `Double.MIN_VALUE` mean?
11. What two different things do `Double.toHexString(0.1)` and `Double.doubleToLongBits(0.1)` represent?
12. When should doubleToRawLongBits be used instead of doubleToLongBits?
13. Why do +0.0 and -0.0 compare equal with == yet have different raw bits?
14. Why should hex floats not be used instead of BigDecimal for currency?

### Suggested Answers

1. Significand 1.5 times 2, equal to 3.0.
2. 2^-4, equal to 0.0625.
3. Missing the exponent starting with p/P.
4. Double, because there is no float suffix.
5. Use `0x1.8p1f`.
6. 1/10 has a factor of 5 in the denominator, so its binary expansion repeats.
7. No. It is the closest double value to 1/10.
8. Float has 24 bits of precision; double has 53 bits of precision.
9. The literal lies halfway between two adjacent floats and ties-to-even chooses 1.0f.
10. The smallest non-zero positive values, belonging to the subnormal region.
11. toHexString describes the numeric value in hex notation; doubleToLongBits returns the binary64 bit pattern.
12. When needing to preserve a raw NaN payload if the runtime preserves that pattern.
13. The `==` operator compares numeric values; raw bits also include the sign field.
14. Hex floats are still binary float/double; BigDecimal from String represents exact decimals.

## 29. Checklist for Using Hexadecimal Floating-Point Literals

Before putting a hex literal into code, check:

1. **Syntax:** does the literal have prefix 0x and exponent p/P?
2. **Exponent:** is it understood that p is a power of base 2?
3. **Type:** does the literal need float or double?
4. **Suffix:** is there an f/F suffix when float is needed?
5. **Significand:** does the number of significant bits exceed the target type's precision?
6. **Rounding:** is the result rounded upon type conversion?
7. **Range:** is the value within the finite range, and could it fall into subnormal?
8. **Representation:** is value notation or raw bit pattern needed?
9. **Round-trip:** has it been verified using toHexString and parse methods?
10. **Special values:** are NaN, infinity, and signed zero handled?
11. **Decimal semantics:** does business logic require exact decimal?
12. **Readability:** does a hex literal help readers understand better than a decimal literal?
13. **Tests:** are boundary values, tie rounding, and float/double types tested?
14. **Compatibility:** do examples use Java 5 syntax, avoiding numeric underscores or binary integer literals added in Java 7?

Hexadecimal floating-point literals use a base-16 significand and a base-2 exponent to express floating-point values. They help read and reproduce known binary values accurately, though results remain subject to float/double precision and rounding rules. Use toHexString to inspect values, Bits methods to view bit patterns, and BigDecimal when business requirements demand exact decimal numbers. This technique remains useful when testing, debugging, and working with IEEE 754 in modern Java.
